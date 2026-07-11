/**
 * Governance Service
 *
 * Enforces k-of-n approval before a credential can be removed from the
 * accumulator. Proposal state and distributed locks are stored in Redis so
 * multiple replicas cannot execute the same proposal concurrently.
 */

const express = require('express');
const axios = require('axios');
const crypto = require('crypto');
const jwt = require('jsonwebtoken');
const { createClient } = require('redis');
const helmet = require('helmet');
const fs = require('fs');
const path = require('path');

const app = express();
app.set('trust proxy', 1);
app.use(helmet());
app.use(express.json({ limit: '64kb' }));

const THRESHOLD = Number.parseInt(process.env.GOVERNANCE_THRESHOLD || '3', 10);
const ACCUMULATOR_URL = process.env.ACCUMULATOR_URL || 'http://localhost:8080';
const ACCUMULATOR_GOVERNANCE_KEY =
    process.env.ACCUMULATOR_GOVERNANCE_KEY || 'dev-governance-key-1';
const ISSUER_ADMIN_URL = process.env.ISSUER_ADMIN_URL || 'http://localhost:8001';
const CUSTOM_ACCUMULATOR_SHADOW =
    process.env.CUSTOM_ACCUMULATOR_SHADOW === 'true';
const REDIS_URL = process.env.REDIS_URL || 'redis://localhost:6379';
const JWT_SECRET = process.env.JWT_SECRET;
const PROPOSAL_TTL_SECONDS = Number.parseInt(
    process.env.PROPOSAL_TTL_SECONDS || '86400',
    10
);
const LOCK_TTL_MS = 30000;

if (!JWT_SECRET) {
    console.error('[CRITICAL] JWT_SECRET is missing.');
    process.exit(1);
}
if (!Number.isInteger(THRESHOLD) || THRESHOLD < 1) {
    console.error('[CRITICAL] GOVERNANCE_THRESHOLD must be a positive integer.');
    process.exit(1);
}
if (!Number.isInteger(PROPOSAL_TTL_SECONDS) || PROPOSAL_TTL_SECONDS < 60) {
    console.error('[CRITICAL] PROPOSAL_TTL_SECONDS must be at least 60.');
    process.exit(1);
}

function buildRedisUrl(baseUrl, password) {
    if (!password) return baseUrl;
    const u = new URL(baseUrl);
    u.password = encodeURIComponent(password);
    return u.toString();
}

const redisClient = createClient({
    url: buildRedisUrl(REDIS_URL, process.env.REDIS_PASSWORD)
});
redisClient.on('error', (err) => console.error('[Redis] Client Error', err));

const VALIDATORS = {};
const KEYS_DIR = process.env.VALIDATOR_KEYS_PATH;

if (KEYS_DIR && fs.existsSync(KEYS_DIR)) {
    for (const file of fs.readdirSync(KEYS_DIR)) {
        if (!file.endsWith('.pub')) continue;
        const name = path.basename(file, '.pub');
        VALIDATORS[name] = {
            publicKey: fs.readFileSync(path.join(KEYS_DIR, file), 'utf8')
        };
    }
    console.log(
        `[Security] Loaded ${Object.keys(VALIDATORS).length} validators from ${KEYS_DIR}`
    );
} else {
    console.warn('[Security] No validator public-key directory is mounted.');
}

if (Object.keys(VALIDATORS).length < THRESHOLD) {
    console.error(
        `[CRITICAL] Only ${Object.keys(VALIDATORS).length} validators are configured; ` +
        `threshold is ${THRESHOLD}. Refusing to start.`
    );
    if (require.main === module) process.exit(1);
}

function stableStringify(value) {
    if (Array.isArray(value)) {
        return `[${value.map(stableStringify).join(',')}]`;
    }
    if (value && typeof value === 'object') {
        return `{${Object.keys(value)
            .sort()
            .map((key) => `${JSON.stringify(key)}:${stableStringify(value[key])}`)
            .join(',')}}`;
    }
    return JSON.stringify(value);
}

function signingMessage(proposal) {
    return `${proposal.id}:${proposal.action}:${stableStringify(proposal.payload)}`;
}

function proposalKey(id) {
    return `proposal:${id}`;
}

function idempotencyKey(value) {
    const digest = crypto.createHash('sha256').update(value).digest('hex');
    return `proposal-idempotency:${digest}`;
}

async function saveProposal(proposal) {
    proposal.updatedAt = new Date().toISOString();
    await redisClient.set(proposalKey(proposal.id), JSON.stringify(proposal), {
        EX: PROPOSAL_TTL_SECONDS
    });
}

async function loadProposal(id) {
    const raw = await redisClient.get(proposalKey(id));
    return raw ? JSON.parse(raw) : null;
}

function publicProposal(proposal) {
    return {
        ...proposal,
        proposalId: proposal.id,
        signingMessage: signingMessage(proposal),
        threshold: THRESHOLD,
        validatorCount: Object.keys(VALIDATORS).length
    };
}

const requireAdmin = (req, res, next) => {
    const authHeader = req.headers.authorization;
    if (authHeader?.startsWith('Bearer ')) {
        try {
            const payload = jwt.verify(authHeader.slice(7), JWT_SECRET, {
                algorithms: ['HS256']
            });
            if (payload.role === 'admin') {
                req.user = payload;
                return next();
            }
        } catch (_) {
            // Return the same response for malformed and unauthorized tokens.
        }
    }
    return res.status(403).json({ error: 'Forbidden: Admins Only' });
};

async function acquireProposalLock(id) {
    const token = crypto.randomUUID();
    const key = `proposal-lock:${id}`;
    const acquired = await redisClient.set(key, token, { NX: true, PX: LOCK_TTL_MS });
    return acquired ? { key, token } : null;
}

async function releaseProposalLock(lock) {
    if (!lock) return;
    try {
        await redisClient.eval(
            `if redis.call("get", KEYS[1]) == ARGV[1]
             then return redis.call("del", KEYS[1])
             else return 0 end`,
            { keys: [lock.key], arguments: [lock.token] }
        );
    } catch (error) {
        console.error(`[Redis] Failed to release lock ${lock.key}:`, error);
    }
}

function validateRevocationPayload(payload) {
    if (!payload || typeof payload !== 'object') {
        return 'payload is required';
    }
    if (typeof payload.rev_reg_id !== 'string' || !payload.rev_reg_id) {
        return 'payload.rev_reg_id is required for native AnonCreds revocation';
    }
    if (typeof payload.cred_rev_id !== 'string' || !payload.cred_rev_id) {
        return 'payload.cred_rev_id is required for native AnonCreds revocation';
    }
    if (typeof payload.issuer_id !== 'string' || !payload.issuer_id) {
        return 'payload.issuer_id is required';
    }
    return null;
}

async function executeProposal(proposal) {
    if (proposal.action !== 'REVOKE_CREDENTIAL') {
        return { simulated: true, action: proposal.action };
    }

    // The mature AnonCreds CL accumulator implementation in ACA-Py is the
    // authoritative status mechanism. Governance authorizes the operation;
    // it does not reimplement accumulator cryptography.
    const issuerResponse = await axios.post(
        `${ISSUER_ADMIN_URL}/revocation/revoke`,
        {
            rev_reg_id: proposal.payload.rev_reg_id,
            cred_rev_id: proposal.payload.cred_rev_id,
            publish: true
        },
        { timeout: 15000 }
    );

    const execution = { anoncredsRevocation: issuerResponse.data };

    // Temporary migration telemetry only. This state is never accepted by a
    // verifier and may be removed after migration measurements are complete.
    if (CUSTOM_ACCUMULATOR_SHADOW && proposal.payload.cred_hash) {
        const shadowResponse = await axios.post(
            `${ACCUMULATOR_URL}/accumulator/revoke`,
            {
                cred_hash: proposal.payload.cred_hash,
                issuer_id: proposal.payload.issuer_id,
                reason: proposal.payload.reason || null,
                proposal_id: proposal.id
            },
            {
                timeout: 8000,
                headers: {
                    'Content-Type': 'application/json',
                    'x-governance-key': ACCUMULATOR_GOVERNANCE_KEY
                }
            }
        );
        execution.legacyShadow = shadowResponse.data;
    }

    return execution;
}

async function executeApprovedProposal(proposal) {
    proposal.status = 'EXECUTING';
    proposal.executionAttempts = (proposal.executionAttempts || 0) + 1;
    await saveProposal(proposal);

    try {
        proposal.execution = await executeProposal(proposal);
        proposal.status = 'EXECUTED';
        proposal.executedAt = new Date().toISOString();
        proposal.lastError = null;
        proposal.executionStatusCode = null;
    } catch (error) {
        proposal.status = 'EXECUTION_FAILED';
        proposal.executionStatusCode =
            Number.isInteger(error.response?.status)
                ? error.response.status
                : 502;
        proposal.lastError =
            error.response?.data?.detail ||
            error.response?.data?.error ||
            error.message ||
            'Execution failed';
    }

    await saveProposal(proposal);
    return proposal;
}

// Create an idempotent proposal.
app.post('/proposals', requireAdmin, async (req, res, next) => {
    try {
        const action = req.body.action;
        if (!['REVOKE_CREDENTIAL', 'MOCK_REVOKE'].includes(action)) {
            return res.status(400).json({ error: 'Unsupported proposal action' });
        }

        if (action === 'REVOKE_CREDENTIAL') {
            const validationError = validateRevocationPayload(req.body.payload);
            if (validationError) {
                return res.status(422).json({ error: validationError });
            }
        }

        const requestKey =
            req.body.idempotencyKey ||
            `${action}:${stableStringify(req.body.payload || {})}`;
        const dedupeKey = idempotencyKey(requestKey);
        const existingId = await redisClient.get(dedupeKey);
        if (existingId) {
            const existing = await loadProposal(existingId);
            if (existing) {
                return res.status(200).json({
                    ...publicProposal(existing),
                    idempotentReplay: true
                });
            }
            // Recover from a crash between claiming the idempotency key and
            // persisting the proposal record.
            await redisClient.del(dedupeKey);
        }

        const proposalId = crypto.randomUUID();
        const now = new Date().toISOString();
        const proposal = {
            id: proposalId,
            action,
            payload: req.body.payload || {},
            requestor: req.user.username || req.user.sub || 'admin',
            approvals: [],
            status: 'PENDING',
            createdAt: now,
            updatedAt: now,
            executionAttempts: 0
        };

        const claimed = await redisClient.set(dedupeKey, proposalId, {
            NX: true,
            EX: PROPOSAL_TTL_SECONDS
        });
        if (!claimed) {
            const concurrentId = await redisClient.get(dedupeKey);
            const concurrentProposal = concurrentId
                ? await loadProposal(concurrentId)
                : null;
            if (concurrentProposal) {
                return res.status(200).json({
                    ...publicProposal(concurrentProposal),
                    idempotentReplay: true
                });
            }
            return res.status(409).json({ error: 'Proposal creation conflict' });
        }

        await saveProposal(proposal);
        return res.status(201).json(publicProposal(proposal));
    } catch (error) {
        return next(error);
    }
});

app.get('/proposals', requireAdmin, async (req, res, next) => {
    try {
        const proposals = [];
        for await (const key of redisClient.scanIterator({
            MATCH: 'proposal:*',
            COUNT: 100
        })) {
            const raw = await redisClient.get(key);
            if (!raw) continue;
            const proposal = JSON.parse(raw);
            if (req.query.status && proposal.status !== req.query.status) continue;
            proposals.push(publicProposal(proposal));
        }
        proposals.sort((a, b) => b.createdAt.localeCompare(a.createdAt));
        return res.json({ proposals });
    } catch (error) {
        return next(error);
    }
});

app.get('/proposals/:id', requireAdmin, async (req, res, next) => {
    try {
        const proposal = await loadProposal(req.params.id);
        if (!proposal) return res.status(404).json({ error: 'Not Found' });
        return res.json(publicProposal(proposal));
    } catch (error) {
        return next(error);
    }
});

app.post('/proposals/:id/approve', async (req, res, next) => {
    const { id } = req.params;
    const { validatorId, signature } = req.body;
    let lock;

    try {
        if (!VALIDATORS[validatorId]) {
            return res.status(400).json({ error: 'Unknown validator' });
        }
        if (typeof signature !== 'string' || !signature) {
            return res.status(422).json({ error: 'signature is required' });
        }

        lock = await acquireProposalLock(id);
        if (!lock) {
            return res.status(409).json({ error: 'Proposal is being updated; retry' });
        }

        let proposal = await loadProposal(id);
        if (!proposal) return res.status(404).json({ error: 'Not Found' });
        if (proposal.approvals.includes(validatorId)) {
            return res.status(409).json({ error: 'Validator already voted' });
        }
        if (proposal.status !== 'PENDING') {
            return res.status(409).json({ error: `Proposal is ${proposal.status}` });
        }

        let verified = false;
        try {
            verified = crypto.verify(
                null,
                Buffer.from(signingMessage(proposal)),
                crypto.createPublicKey(VALIDATORS[validatorId].publicKey),
                Buffer.from(signature, 'base64')
            );
        } catch (error) {
            console.warn(
                `[Security] Signature verification error for ${validatorId}: ${error.message}`
            );
        }
        if (!verified) {
            return res.status(401).json({ error: 'Invalid validator signature' });
        }

        proposal.approvals.push(validatorId);
        proposal.approvalRecords = [
            ...(proposal.approvalRecords || []),
            { validatorId, approvedAt: new Date().toISOString() }
        ];

        if (proposal.approvals.length < THRESHOLD) {
            await saveProposal(proposal);
            return res.json(publicProposal(proposal));
        }

        proposal.status = 'APPROVED';
        proposal.approvedAt = new Date().toISOString();
        await saveProposal(proposal);
        proposal = await executeApprovedProposal(proposal);
        if (proposal.status === 'EXECUTION_FAILED') {
            return res
                .status(proposal.executionStatusCode || 502)
                .json(publicProposal(proposal));
        }
        return res.json(publicProposal(proposal));
    } catch (error) {
        return next(error);
    } finally {
        await releaseProposalLock(lock);
    }
});

app.post('/proposals/:id/retry', requireAdmin, async (req, res, next) => {
    let lock;
    try {
        lock = await acquireProposalLock(req.params.id);
        if (!lock) {
            return res.status(409).json({ error: 'Proposal is being updated; retry' });
        }

        let proposal = await loadProposal(req.params.id);
        if (!proposal) return res.status(404).json({ error: 'Not Found' });
        if (proposal.approvals.length < THRESHOLD) {
            return res.status(409).json({ error: 'Threshold has not been met' });
        }
        if (!['APPROVED', 'EXECUTING', 'EXECUTION_FAILED'].includes(proposal.status)) {
            return res.status(409).json({ error: `Proposal is ${proposal.status}` });
        }

        proposal = await executeApprovedProposal(proposal);
        if (proposal.status === 'EXECUTION_FAILED') {
            return res
                .status(proposal.executionStatusCode || 502)
                .json(publicProposal(proposal));
        }
        return res.json(publicProposal(proposal));
    } catch (error) {
        return next(error);
    } finally {
        await releaseProposalLock(lock);
    }
});

app.get('/health', (req, res) => {
    res.status(200).json({
        status: 'ok',
        threshold: THRESHOLD,
        validators: Object.keys(VALIDATORS).length,
        redisReady: redisClient.isReady
    });
});

app.use((err, req, res, next) => {
    console.error(err);
    res.status(500).json({ error: 'Internal Error' });
});

const PORT = Number.parseInt(process.env.PORT || '3000', 10);
let server;

async function startService() {
    try {
        await redisClient.connect();
        console.log('[Redis] Client connected successfully.');
        server = app.listen(PORT, () => {
            console.log(`Governance Service running on port ${PORT}`);
        });
    } catch (err) {
        console.error('Failed to start Governance Service:', err);
        process.exit(1);
    }
}

async function shutdown(signal) {
    console.log(`[Shutdown] ${signal} received.`);
    if (server) {
        await new Promise((resolve) => server.close(resolve));
    }
    if (redisClient.isOpen) await redisClient.quit();
    process.exit(0);
}

if (require.main === module) {
    startService();
    process.on('SIGTERM', () => shutdown('SIGTERM'));
    process.on('SIGINT', () => shutdown('SIGINT'));
}

module.exports = {
    app,
    redisClient,
    stableStringify,
    signingMessage,
    executeProposal
};

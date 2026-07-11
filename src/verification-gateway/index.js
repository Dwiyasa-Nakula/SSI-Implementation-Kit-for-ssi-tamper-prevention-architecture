/**
 * Verification Gateway
 *
 * 
 * - Redis distributed rate limiting
 * - JWT + API-key auth with RBAC
 * - Helmet security headers
 * - Trillian/Rekor audit log
 * - Graceful SIGTERM shutdown
 * - Input validation (express-validator)
 * - Native AnonCreds presentation and non-revocation verification by ACA-Py.
 * - Fail-closed FROST token signing through an independently operated signer group.
 */

const express = require('express');
const axios = require('axios');
const crypto = require('crypto');
const jwt = require('jsonwebtoken');
const { createClient } = require('redis');
const rateLimit = require('express-rate-limit');
const RedisStore = require('rate-limit-redis').default;
const { body, validationResult } = require('express-validator');
const helmet = require('helmet');
const fs = require('fs');
 
const { ThresholdSigner } = require('./threshold_signer');
 
const app = express();
app.set('trust proxy', 1);
app.use(helmet());
app.use(express.json({ limit: '1mb' }));
 
// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------
 
const AGENT_ADMIN_URL   = process.env.AGENT_ADMIN_URL   || 'http://127.0.0.1:8021';
const TRILLIAN_URL      = process.env.TRILLIAN_LOG_URL  || 'http://rekor-server:3000';
const REDIS_URL         = process.env.REDIS_URL         || 'redis://localhost:6379';
const JWT_SECRET        = process.env.JWT_SECRET;
const API_KEYS          = process.env.API_KEYS ? process.env.API_KEYS.split(',') : [];
const WEBHOOK_SECRET    = process.env.WEBHOOK_SECRET;
const NODE_ID           = process.env.NODE_ID           || 'vg-node-1';
const FROST_SIGNER_URL  = process.env.FROST_SIGNER_URL;
const FROST_KEY_ID      = process.env.FROST_KEY_ID;
const FROST_PUBLIC_KEY  = process.env.FROST_GROUP_PUBLIC_KEY ||
  (process.env.FROST_GROUP_PUBLIC_KEY_B64
    ? Buffer.from(process.env.FROST_GROUP_PUBLIC_KEY_B64, 'base64').toString('utf8')
    : null) ||
  (process.env.FROST_GROUP_PUBLIC_KEY_PATH
    ? fs.readFileSync(process.env.FROST_GROUP_PUBLIC_KEY_PATH, 'utf8')
    : null);
 
if (!JWT_SECRET) {
  console.error('[CRITICAL] JWT_SECRET is missing. Exiting.');
  process.exit(1);
}
 
// ---------------------------------------------------------------------------
// ThresholdSigner initialisation
// ---------------------------------------------------------------------------
 
const signer = new ThresholdSigner({
  signerUrl: FROST_SIGNER_URL,
  groupPublicKey: FROST_PUBLIC_KEY,
  keyId: FROST_KEY_ID,
});

// Ephemeral PoC audit signer. Rekor hashedrekord entries require a valid
// X.509-compatible signature and public key; placeholder values are rejected.
const auditKeyPair = crypto.generateKeyPairSync('ec', {
  namedCurve: 'prime256v1',
});
const auditPublicKeyPem = auditKeyPair.publicKey.export({
  type: 'spki',
  format: 'pem',
});
 
// ---------------------------------------------------------------------------
// Redis client
// ---------------------------------------------------------------------------
 
const redisClient = createClient({
  url: REDIS_URL,
  password: process.env.REDIS_PASSWORD || undefined,
  socket: {
    reconnectStrategy: (retries) => {
      if (retries > 20) return new Error('Redis: too many retries');
      return Math.min(retries * 100, 3000);   // exponential backoff up to 3s
    },
  },
});
redisClient.on('error',        err => console.error('[Redis] Client Error', err.message));
redisClient.on('connect',      ()  => console.log('[Redis] Client connected successfully.'));
redisClient.on('reconnecting', ()  => console.log('[Redis] Reconnecting…'));
 
// ---------------------------------------------------------------------------
// Auth middleware
// ---------------------------------------------------------------------------
 
const authMiddleware = (req, res, next) => {
  const apiKey = req.headers['x-api-key'];
  if (apiKey && API_KEYS.includes(apiKey)) {
    req.user = { id: 'system', role: 'verifier_system' };
    return next();
  }
  const authHeader = req.headers['authorization'];
  if (authHeader && authHeader.startsWith('Bearer ')) {
    try {
      req.user = jwt.verify(authHeader.split(' ')[1], JWT_SECRET);
      return next();
    } catch (_) { /* fall through */ }
  }
  return res.status(401).json({ error: 'Unauthorized' });
};
 
const requireVerifierRole = (req, res, next) => {
  const role = req.user?.role;
  if (role !== 'verifier' && role !== 'verifier_system') {
    return res.status(403).json({ error: 'Forbidden: verifier role required' });
  }
  next();
};
 
// ---------------------------------------------------------------------------
// Audit log helper (Trillian / Rekor)
// ---------------------------------------------------------------------------
 
async function appendAuditLog(_exchangeId, _proofData) {
  const now = new Date();
  now.setMinutes(0, 0, 0);
  const auditRecord = Buffer.from(JSON.stringify({
    eventId: crypto.randomUUID(),
    timeBucket: now.toISOString(),
    result: 'VALID',
    policy: 'anoncreds-non-revocation-v1',
  }));
  const artifactHash = crypto
    .createHash('sha256')
    .update(auditRecord)
    .digest('hex');
  const signature = crypto
    .sign('sha256', auditRecord, auditKeyPair.privateKey)
    .toString('base64');

  try {
    const response = await axios.post(`${TRILLIAN_URL}/api/v1/log/entries`, {
      kind:       'hashedrekord',
      apiVersion: '0.0.1',
      spec: {
        signature: {
          content: signature,
          publicKey: {
            content: Buffer.from(auditPublicKeyPem).toString('base64'),
          },
        },
        data: {
          hash: {
            algorithm: 'sha256',
            value: artifactHash,
          },
        },
      },
    });
    console.log(`[Audit] Rekor entry appended for exchange ${exchangeId}`);
    return response.data;
  } catch (e) {
    const detail = e.response?.data || e.message;
    console.error(`[Audit] Rekor append failed: ${JSON.stringify(detail)}`);
    throw e;
  }
}
 
// ---------------------------------------------------------------------------
// Core verification handler (called from webhook)
// ---------------------------------------------------------------------------
 
async function handleSuccessfulVerification(exchangeId, proofData, audience) {
  // Webhooks may omit the full proof transcript. Read the authoritative
  // exchange record before enforcing the non-revocation invariant.
  const recordResponse = await axios.get(
    `${AGENT_ADMIN_URL}/present-proof-2.0/records/${exchangeId}`,
    { timeout: 5000 }
  );
  const proofRecord = recordResponse.data || proofData;

  // 1. Append tamper-evident audit log
  await appendAuditLog(exchangeId, proofRecord);

  // ACA-Py has already verified the randomized AnonCreds presentation,
  // including the requested non-revocation proof. Never copy holder or
  // credential identifiers, revocation indices, or proof transcripts into
  // the result token.
  const presentation =
    proofRecord?.by_format?.pres?.indy || proofRecord?.presentation || {};
  const identifiers = presentation.identifiers || [];
  const revocationTimestamps = identifiers
    .filter(identifier => identifier.rev_reg_id && identifier.timestamp)
    .map(identifier => identifier.timestamp);
  if (identifiers.length === 0 || revocationTimestamps.length !== identifiers.length) {
    throw new Error('Verified presentation lacks a non-revocation proof for every credential');
  }
  const verificationData = {
    exchangeId,
    audience,
    result: 'VALID',
    anoncredsVerified: true,
    nonRevocationVerified: true,
    revocationTimestamp:
      revocationTimestamps.length > 0 ? Math.min(...revocationTimestamps) : null,
  };
 
  // Issue one FROST group signature. Signer failure is not downgraded.
  let tokenData = null;
  try {
    tokenData = await signer.issueToken(verificationData);
    console.log(`[FROST] Token issued for exchange ${exchangeId}, key=${tokenData.signature.key_id}`);
  } catch (err) {
    console.error(`[FROST] Failed to issue token: ${err.message}`);
    throw err;
  }
 
  // 5. Store token in Redis for RP to retrieve
  if (tokenData && redisClient.isReady) {
    await redisClient.set(
      `vtoken:${exchangeId}`,
      JSON.stringify({
        token: tokenData.token,
        claim: tokenData.claim,
        signature: tokenData.signature,
      }),
      { EX: 300 }
    );
  }
 
  return tokenData;
}
 
// ---------------------------------------------------------------------------
// Server startup
// ---------------------------------------------------------------------------
 
const PORT = 4000;
 
async function startServer() {
  await redisClient.connect();
  console.log('[Redis] Connected and ready');
 
  // Rate limiter
  const limiter = rateLimit({
    windowMs: 15 * 60 * 1000,
    max:      1000,
    standardHeaders: true,
    legacyHeaders:   false,
    store: new RedisStore({ sendCommand: (...args) => redisClient.sendCommand(args) }),
    message: { error: 'Too many requests' },
  });
  app.use(limiter);
 
  // ── Routes ──────────────────────────────────────────────────────────────
 
  // Health
  app.get('/health', (req, res) => res.status(200).send('OK'));
 
  // ── POST /verify ─────────────────────────────────────────────────────────
  app.post(
    '/verify',
    authMiddleware,
    requireVerifierRole,
    [
      body('connection_id')
        .isString()
        .notEmpty()
        .withMessage('connection_id is required'),
      body('proof_request_data').exists().isObject().withMessage('proof_request_data is required and must be an object'),
      body('proof_request_data.non_revoked.from')
        .isInt({ min: 1 })
        .withMessage('a native AnonCreds non_revoked.from timestamp is required'),
      body('proof_request_data.non_revoked.to')
        .isInt({ min: 1 })
        .custom((value, { req }) => value === req.body.proof_request_data.non_revoked.from)
        .withMessage('non_revoked.from and non_revoked.to must be identical'),
    ],
    async (req, res, next) => {
      const errors = validationResult(req);
      if (!errors.isEmpty()) return res.status(400).json({ errors: errors.array() });
 
      try {
        // Send proof request to holder via ACA-Py (v2 API)
        const connectionId = req.body.connection_id;
        const acaResp = await axios.post(
          `${AGENT_ADMIN_URL}/present-proof-2.0/send-request`,
          {
            connection_id: connectionId,
            presentation_request: {
              indy: req.body.proof_request_data,
            },
            trace: false,
          }
        );
 
        // v2 API uses pres_ex_id
        const presentation_exchange_id = acaResp.data.pres_ex_id || acaResp.data.presentation_exchange_id;
        const presentation_request = acaResp.data.pres_request || acaResp.data.presentation_request;
 
        // Store session
        await redisClient.set(
          `session:${presentation_exchange_id}`,
          JSON.stringify({
            timestamp: new Date().toISOString(),
            status:    'REQUEST_SENT',
            requestor: req.user.id,
            connection_id: connectionId,
          }),
          { EX: 3600 }
        );
 
        return res.json({
          presentation_exchange_id,
          request_url:    presentation_request,
          status_protocol: 'AnonCreds CL accumulator non-revocation proof',
        });
 
      } catch (err) { next(err); }
    }
  );
 
  // ── POST /verify-token  (RP retrieves the threshold-signed token) ─────────
  app.get('/verify-token/:exchangeId', authMiddleware, async (req, res, next) => {
    try {
      const raw = await redisClient.get(`vtoken:${req.params.exchangeId}`);
      if (!raw) return res.status(404).json({ error: 'Token not found or expired' });
 
      const data = JSON.parse(raw);
 
      // Also return verification result for RP
      return res.json({
        token:           data.token,
        claim:           data.claim,
        threshold_info: {
          node_id:      NODE_ID,
          scheme:       data.signature?.scheme,
          key_id:       data.signature?.key_id,
          key_epoch:    data.signature?.key_epoch,
          description:  'one FROST group signature; threshold enforcement is internal to the signer group',
        },
      });
    } catch (err) { next(err); }
  });
 
  // ── POST /verify-token/validate  (RP validates a threshold token) ─────────
  app.post('/verify-token/validate', (req, res) => {
    const { token } = req.body;
    if (!token) return res.status(400).json({ error: 'token field required' });
 
    const result = ThresholdSigner.verifyToken(token, FROST_PUBLIC_KEY, FROST_KEY_ID);
    return res.json(result);
  });
 
  // ── Webhook from ACA-Py ───────────────────────────────────────────────────
  const handleProofWebhook = async (req, res, next) => {
    const webhookKey = req.headers['x-api-key'];
    if (WEBHOOK_SECRET && webhookKey !== WEBHOOK_SECRET && req.ip !== '127.0.0.1') {
      return res.status(401).json({ error: 'Unauthorized webhook' });
    }
 
    try {
      const { state, verified } = req.body;
      const presentation_exchange_id = req.body.pres_ex_id || req.body.presentation_exchange_id;
 
      const verificationSucceeded =
        ['verified', 'done'].includes(state) &&
        (verified === 'true' || verified === true);

      if (verificationSucceeded && presentation_exchange_id) {
        const sessionRaw = await redisClient.get(`session:${presentation_exchange_id}`);
        const existingToken = await redisClient.get(
          `vtoken:${presentation_exchange_id}`
        );
        if (existingToken) {
          return res.status(200).send();
        }

        const processingKey = `verification-processing:${presentation_exchange_id}`;
        const acquired = await redisClient.set(
          processingKey,
          NODE_ID,
          { NX: true, EX: 60 }
        );
        if (!acquired) {
          return res.status(202).send();
        }

        try {
          const session = sessionRaw ? JSON.parse(sessionRaw) : null;
          await handleSuccessfulVerification(
            presentation_exchange_id,
            req.body,
            session?.requestor
          );

          if (session) {
            session.status = 'VERIFIED_AND_LOGGED';
            await redisClient.set(
              `session:${presentation_exchange_id}`,
              JSON.stringify(session),
              { EX: 3600 }
            );
          }
        } catch (error) {
          await redisClient.del(processingKey);
          throw error;
        }
      }
 
      return res.status(200).send();
    } catch (err) { next(err); }
  };

  app.post('/webhooks/topic/present_proof/', handleProofWebhook);
  app.post('/webhooks/topic/present_proof_v2_0/', handleProofWebhook);

  // ── Error handler ─────────────────────────────────────────────────────────
  app.use((err, req, res, _next) => {
    console.error('[Error]', err);
    const status = Number.isInteger(err.response?.status)
      ? err.response.status
      : 500;
    const detail =
      err.response?.data?.detail ||
      err.response?.data?.error ||
      err.message ||
      'Internal Server Error';
    res.status(status).json({ error: detail });
  });
 
  // ── Listen ────────────────────────────────────────────────────────────────
  const server = app.listen(PORT, () => {
    console.log(`Verification Gateway (node: ${NODE_ID}, FROST key: ${FROST_KEY_ID}) on port ${PORT}`);
  });
 
  process.on('SIGTERM', async () => {
    console.log('SIGTERM — shutting down gracefully…');
    server.close(async () => {
      await redisClient.quit();
      process.exit(0);
    });
  });
}
 
startServer().catch(err => {
  console.error('Startup failed:', err);
  process.exit(1);
});

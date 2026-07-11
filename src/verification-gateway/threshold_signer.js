/**
 * FROST threshold-signing adapter.
 *
 * Cryptographic operations, DKG, refresh, and share repair deliberately live
 * outside this process. The configured signer must use the audited Zcash
 * Foundation FROST implementation. This adapter only constructs a JWS signing
 * input, asks the signer group to sign it, and verifies the resulting ordinary
 * Ed25519 signature against a pinned group public key.
 *
 * There is no local, HMAC, single-signer, or synthetic fallback. An unavailable
 * threshold signer therefore stops token issuance instead of weakening it.
 */

const crypto = require('crypto');

function b64url(value) {
  return Buffer.from(value).toString('base64url');
}

function decodeJsonPart(part, name) {
  try {
    return JSON.parse(Buffer.from(part, 'base64url').toString('utf8'));
  } catch (_) {
    throw new Error(`Malformed JWS ${name}`);
  }
}

class ThresholdSigner {
  constructor({ signerUrl, groupPublicKey, keyId, timeoutMs = 10000, httpClient }) {
    if (!signerUrl) throw new Error('FROST_SIGNER_URL is required');
    if (!groupPublicKey) throw new Error('FROST_GROUP_PUBLIC_KEY is required');
    if (!keyId) throw new Error('FROST_KEY_ID is required');

    this.signerUrl = signerUrl.replace(/\/$/, '');
    this.groupPublicKey = crypto.createPublicKey(groupPublicKey);
    this.keyId = keyId;
    this.timeoutMs = timeoutMs;
    this.httpClient = httpClient || require('axios');
  }

  buildClaim(verificationData) {
    const now = Math.floor(Date.now() / 1000);
    return {
      jti: crypto.randomUUID(),
      iat: now,
      exp: now + 300,
      iss: 'ssi-verification-gateway',
      aud: verificationData.audience || 'ssi-relying-party',
      type: 'VERIFICATION_RESULT',
      exchange_id: verificationData.exchangeId,
      result: verificationData.result,
      anoncreds_verified: verificationData.anoncredsVerified === true,
      non_revocation_verified: verificationData.nonRevocationVerified === true,
      revocation_timestamp: verificationData.revocationTimestamp || null,
    };
  }

  async issueToken(verificationData) {
    const claim = this.buildClaim(verificationData);
    const header = { alg: 'EdDSA', typ: 'JWT', kid: this.keyId };
    const signingInput = `${b64url(JSON.stringify(header))}.${b64url(JSON.stringify(claim))}`;

    const response = await this.httpClient.post(
      `${this.signerUrl}/v1/sign`,
      {
        key_id: this.keyId,
        request_id: claim.jti,
        purpose: 'ssi-verification-result-v1',
        message_b64: Buffer.from(signingInput, 'utf8').toString('base64'),
      },
      { timeout: this.timeoutMs, headers: { 'Content-Type': 'application/json' } }
    );

    if (response.data.key_id !== this.keyId) {
      throw new Error('Threshold signer returned an unexpected key_id');
    }
    const signature = Buffer.from(response.data.signature_b64 || '', 'base64');
    if (signature.length !== 64) {
      throw new Error('Threshold signer returned a malformed Ed25519 signature');
    }
    if (!crypto.verify(null, Buffer.from(signingInput), this.groupPublicKey, signature)) {
      throw new Error('Threshold signer returned a signature that fails group-key verification');
    }

    return {
      token: `${signingInput}.${signature.toString('base64url')}`,
      claim,
      signature: {
        scheme: 'FROST-Ed25519-SHA512-v1',
        key_id: this.keyId,
        key_epoch: response.data.key_epoch,
        participants: response.data.participants,
      },
    };
  }

  static verifyToken(token, groupPublicKey, expectedKeyId) {
    try {
      if (!groupPublicKey) throw new Error('FROST group public key is not configured');
      const parts = token.split('.');
      if (parts.length !== 3) throw new Error('Malformed compact JWS');

      const header = decodeJsonPart(parts[0], 'header');
      const claims = decodeJsonPart(parts[1], 'payload');
      if (header.alg !== 'EdDSA') throw new Error('Unexpected JWS algorithm');
      if (expectedKeyId && header.kid !== expectedKeyId) throw new Error('Unexpected key id');
      if (claims.type !== 'VERIFICATION_RESULT') throw new Error('Unexpected token type');
      if (!Number.isInteger(claims.exp) || claims.exp < Math.floor(Date.now() / 1000)) {
        throw new Error('Token expired');
      }

      const valid = crypto.verify(
        null,
        Buffer.from(`${parts[0]}.${parts[1]}`),
        crypto.createPublicKey(groupPublicKey),
        Buffer.from(parts[2], 'base64url')
      );
      return { valid, key_id: header.kid, claims: valid ? claims : undefined };
    } catch (error) {
      return { valid: false, error: error.message };
    }
  }
}

module.exports = { ThresholdSigner };

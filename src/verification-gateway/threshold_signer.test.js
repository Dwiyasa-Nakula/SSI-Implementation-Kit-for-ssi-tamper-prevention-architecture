const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const { ThresholdSigner } = require('./threshold_signer');

function fixture(post) {
  const keys = crypto.generateKeyPairSync('ed25519');
  const publicKey = keys.publicKey.export({ type: 'spki', format: 'pem' });
  return {
    keys,
    signer: new ThresholdSigner({
      signerUrl: 'https://frost.invalid',
      groupPublicKey: publicKey,
      keyId: 'test-key-1',
      httpClient: { post },
    }),
    publicKey,
  };
}

test('accepts one externally produced group signature and emits no stable subject data', async () => {
  let keys;
  const post = async (_url, body) => {
    const message = Buffer.from(body.message_b64, 'base64');
    return {
      data: {
        key_id: 'test-key-1',
        key_epoch: 2,
        participants: 3,
        signature_b64: crypto.sign(null, message, keys.privateKey).toString('base64'),
      },
    };
  };
  const made = fixture(post);
  keys = made.keys;
  const issued = await made.signer.issueToken({
      exchangeId: 'session-only-id',
      result: 'VALID',
      anoncredsVerified: true,
      nonRevocationVerified: true,
      subjectDid: 'must-not-appear',
      credentialHash: 'must-not-appear',
    });
    const checked = ThresholdSigner.verifyToken(
      issued.token,
      made.publicKey,
      'test-key-1'
    );
    assert.equal(checked.valid, true);
    assert.equal(checked.claims.subjectDid, undefined);
    assert.equal(checked.claims.credentialHash, undefined);
  assert.equal(issued.signature.participants, 3);
});

test('fails closed when the threshold signer is unavailable', async () => {
  const { signer } = fixture(async () => { throw new Error('quorum unavailable'); });
  await assert.rejects(
    signer.issueToken({ exchangeId: 'x', result: 'VALID' }),
    /quorum unavailable/
  );
});

test('rejects a signature under any key other than the pinned group key', async () => {
  const attacker = crypto.generateKeyPairSync('ed25519');
  const { signer } = fixture(async (_url, body) => ({
    data: {
      key_id: 'test-key-1',
      signature_b64: crypto
        .sign(null, Buffer.from(body.message_b64, 'base64'), attacker.privateKey)
        .toString('base64'),
    },
  }));
  await assert.rejects(
    signer.issueToken({ exchangeId: 'x', result: 'VALID' }),
    /fails group-key verification/
  );
});

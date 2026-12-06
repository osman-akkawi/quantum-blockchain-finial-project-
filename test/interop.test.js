import test from 'node:test';
import assert from 'node:assert/strict';
import { createPublicKey, generateKeyPairSync, verify, sign, encapsulate, decapsulate } from 'node:crypto';
import { ml_kem768 } from '@noble/post-quantum/ml-kem.js';
import { createWallet, signPayment } from '../shared/wallet.js';
import { signingBytes, verifyPayment, hex } from '../shared/protocol.js';

// These fixed parameter sets use a DER SubjectPublicKeyInfo with the raw key as the last field.
function spkiOf(reference, raw) {
  const der = reference.export({ format: 'der', type: 'spki' });
  return createPublicKey({ key: Buffer.concat([der.subarray(0, der.length - raw.length), raw]), format: 'der', type: 'spki' });
}

test('OpenSSL and the wallet interoperate in both directions for ML-DSA-65 and ML-KEM-768', () => {
  const dsa = generateKeyPairSync('ml-dsa-65');
  const kem = generateKeyPairSync('ml-kem-768');
  for (let i = 0; i < 16; i++) {
    const wallet = createWallet();
    const tx = signPayment(wallet, { to: wallet.address, amount: i + 1, nonce: 1, expires: 10, memo: null });
    assert.ok(verify(null, signingBytes(tx), spkiOf(dsa.publicKey, wallet.signing.publicKey), Buffer.from(tx.signature, 'hex')));
    const nativeTx = { ...tx, publicKey: dsa.publicKey.export({ format: 'der', type: 'spki' }).subarray(-1952).toString('hex') };
    nativeTx.signature = hex(sign(null, signingBytes(nativeTx), dsa.privateKey));
    verifyPayment(nativeTx);
    const nativeEnvelope = encapsulate(spkiOf(kem.publicKey, wallet.encryption.publicKey));
    assert.equal(hex(nativeEnvelope.sharedKey), hex(ml_kem768.decapsulate(nativeEnvelope.ciphertext, wallet.encryption.secretKey)));
    const webEnvelope = ml_kem768.encapsulate(kem.publicKey.export({ format: 'der', type: 'spki' }).subarray(-1184));
    assert.equal(hex(webEnvelope.sharedSecret), hex(decapsulate(kem.privateKey, webEnvelope.cipherText)));
  }
});

import assert from 'node:assert/strict'
import test from 'node:test'
import { realStackTarget } from '../e2e/support/realStackTarget.ts'

test('real-stack is opt-in and canonicalizes its two supported local origins', () => {
  assert.equal(realStackTarget(undefined), '')
  assert.equal(realStackTarget(''), '')
  assert.equal(realStackTarget('http://localhost:8765'), 'http://127.0.0.1:8765')
  assert.equal(realStackTarget('http://127.0.0.1:8765'), 'http://127.0.0.1:8765')
})

for (const value of [
  'https://production.example.invalid',
  'http://localhost:8000',
  'http://127.0.0.1:8765/other',
  'http://localhost:8765@remote.example.invalid',
  'http://localhost:8765?x=y',
  'http://localhost:8765#fragment',
  'http://user:secret-marker@localhost:8765',
  'http://127.0.0.1.evil.invalid:8765',
]) {
  test(`real-stack rejects unauthorized origin #${value.length}`, () => {
    assert.throws(() => realStackTarget(value), error => {
      assert.ok(error instanceof Error)
      assert.ok(!error.message.includes(value))
      assert.ok(!error.message.includes('secret-marker'))
      return true
    })
  })
}

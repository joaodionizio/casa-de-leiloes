import { fetchCurrentUser } from './api/auth.ts'

// Cookies may change in another tab while a recovery is waiting for a response.
// Check the current account immediately before sending a financial request.
export async function isFinancialOwner(owner: string): Promise<boolean> {
  if (!('window' in globalThis)) return true
  const current = await fetchCurrentUser(AbortSignal.timeout(15_000))
  return current.ok && current.user.role === 'BIDDER' && current.user.email === owner
}

import { useSyncExternalStore } from 'react'
import { financialJournalVersion, subscribeFinancialJournal } from './financialJournal'

export function useFinancialJournal() {
  useSyncExternalStore(subscribeFinancialJournal, financialJournalVersion, financialJournalVersion)
}

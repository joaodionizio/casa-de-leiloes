import ContextHelp from './ContextHelp'
import { HELP } from './contextHelpText'
import type { RefObject } from 'react'
import type { BidRoom } from './api/bids'
import type { WalletResponse } from './api/wallet'
import AppLink from './AppLink'
import type { ConnectionState } from './lotRoomSocket'
import BidForm from './BidForm'
import type { BidNotice } from './bidFeedback'
import type { BidPosition } from './bidPosition'
import BidderSettlementNotice from './BidderSettlementNotice'
import { formatDateTime, formatClock } from './lotTime'
import { formatCents } from './money'

export type Viewer = 'checking' | 'visitor' | 'auctioneer' | 'bidder'
export type Loadable<T> =
  | { status: 'loading' }
  | { status: 'failed' }
  | { status: 'ready'; data: T }

interface LotBidPanelProps {
  connection: ConnectionState
  networkOffline: boolean
  // Leitura manual bem-sucedida com o socket indisponível: dados atuais, mas sem ao vivo.
  manualFresh: boolean
  lotId: string
  viewer: Viewer
  startingBidCents: number
  startsAt: string
  room: BidRoom
  zeroConfirming: boolean
  zeroFailed: boolean
  // 201 aplicado, releitura pública ainda pendente ou falha: mínimo e posição ocultos.
  overlay: boolean
  syncFailed: boolean
  position: BidPosition
  wallet: Loadable<WalletResponse>
  walletStale: boolean
  // Participação ausente ou de outra rodada que a sala exibida: a posição não se calcula.
  participationUnavailable: boolean
  ownAlias: string | null
  ownBidCount: number | null
  participationVerified: boolean
  // Último lance próprio, só com o lote encerrado.
  lastOwnBidCents: number | null
  notice: BidNotice | null
  acceptedSyncFailed: boolean
  refreshing: boolean
  submitting: boolean
  amountText: string
  fieldError: string | undefined
  inputRef: RefObject<HTMLInputElement | null>
  onAmountChange: (value: string) => void
  onSubmit: () => void
  unresolvedBid: boolean
  onRefresh: () => void
}

const POSITION_TEXT: Record<Exclude<BidPosition, 'hidden' | 'neutral'>, string> = {
  winning: '✓ Você está ganhando',
  outbid: '↑ Você foi superado',
}

// Painel operacional da sala (Story 3.5): lance atual, mínimo, tempo, posição, saldo e
// formulário. Tudo vem do read model e do 201; o painel não decide nada.
function LotBidPanel(props: LotBidPanelProps) {
  const { room, viewer, overlay } = props
  const live = room.phase === 'live' && room.settlement_status === 'pending'
  const leaderLowBalance = viewer === 'bidder' && props.position === 'winning' && live
    && props.wallet.status === 'ready' && !props.walletStale && !overlay
    && !props.networkOffline && (props.connection === 'connected' || props.manualFresh)
    && !props.syncFailed && !props.zeroConfirming && !props.zeroFailed
    && !props.participationUnavailable && !props.acceptedSyncFailed && !props.refreshing
    && room.minimum_next_bid_cents !== null
    && props.wallet.data.available_balance_cents < room.minimum_next_bid_cents
  const minimumText = overlay
    ? props.syncFailed
      ? 'Mínimo indisponível'
      : 'Atualizando…'
    : room.minimum_next_bid_cents === null
      ? 'Sem valor possível'
      : formatCents(room.minimum_next_bid_cents)

  return (
    <section className="bid-panel" aria-labelledby="bid-panel-title">
      <h2 id="bid-panel-title">Sala do lote</h2>

      <div className="room-refresh">
        <p className="as-of muted">Situação atualizada às {formatClock(room.as_of)}</p>
        {props.connection !== 'terminal' && <p role="status" className="muted">{props.connection === 'connected'
          ? '● Sala conectada — atualizações ao vivo'
          : props.connection === 'connecting'
            ? 'Conectando à sala…'
            : props.connection === 'reconnecting'
              ? 'Reconectando à sala…'
              : props.networkOffline
                ? 'Sem conexão com a rede'
                : 'Sem atualizações ao vivo. Estado desatualizado; use Atualizar sala.'}</p>}
        {props.manualFresh && props.connection !== 'connected' && props.connection !== 'terminal' && (
          <p className="muted">Dados atualizados por leitura manual; atualizações ao vivo ainda indisponíveis.</p>
        )}
        {props.syncFailed && (
          <p role="alert" className="form-error">
            Não foi possível atualizar a sala. Os dados abaixo são os últimos recebidos e podem
            estar desatualizados; tente novamente.
          </p>
        )}
        <button
          type="button"
          className="button button-secondary"
          onClick={props.onRefresh}
          disabled={props.submitting}
          aria-busy={props.refreshing}
        >
          {props.refreshing ? 'Atualizando…' : 'Atualizar sala'}
        </button>
      </div>

      {room.phase === 'scheduled' && (
        <p className="room-phase-note">Os lances abrem em {formatDateTime(props.startsAt)}</p>
      )}
      {room.phase === 'ended' && (
        <p className="room-phase-note">{room.settlement_status === 'settled' ? 'Encerrado' : 'Encerrado, apurando resultado'}</p>
      )}
      {viewer === 'bidder' && (
        <BidderSettlementNotice
          lotId={props.lotId}
          room={room}
          ownAlias={props.ownAlias}
          ownBidCount={props.ownBidCount}
          participationVerified={props.participationVerified}
          participationUnavailable={props.participationUnavailable}
        />
      )}
      {live && props.zeroConfirming && (
        <p role="status" className="muted">
          Confirmando encerramento com o servidor…
        </p>
      )}
      {live && props.zeroFailed && (
        <p role="alert" className="bid-notice bid-notice-uncertain">
          Não foi possível confirmar o encerramento com o servidor. Use Atualizar sala.
        </p>
      )}

      <dl className="bid-figures">
        <div>
          <dt>{room.current_bid_cents === null ? 'Lance inicial' : 'Lance atual'}</dt>
          <dd className="bid-current">
            {formatCents(room.current_bid_cents ?? props.startingBidCents)}
          </dd>
          {room.current_bid_cents === null && <dd className="muted">Sem lances ainda</dd>}
        </div>

      </dl>

      {viewer === 'bidder' && props.position === 'winning' && (
        <p className="bid-position bid-position-winning">{POSITION_TEXT.winning}</p>
      )}
      {leaderLowBalance && <p className="bid-leader-context muted">Seu saldo disponível no momento também é menor que o próximo lance mínimo.</p>}
      {viewer === 'bidder' && props.position === 'outbid'  && (
        <p className="bid-position bid-position-outbid">{POSITION_TEXT.outbid}</p>
      )}
      <dl className="bid-figures">
        {room.phase !== 'ended' && (
          <div>
            <dt>Próximo lance mínimo <ContextHelp label="Próximo lance mínimo" text={HELP.minimum} /></dt>
            <dd className="bid-minimum">{minimumText}</dd>
          </div>
        )}
      </dl>
      {viewer === 'bidder' && props.participationUnavailable && room.settlement_status !== 'settled' && (
        <p className="muted">Não foi possível carregar sua participação.</p>
      )}
      {viewer === 'bidder' && props.ownAlias !== null && (
        <p className="muted bid-own-alias">
          <span>Seu pseudônimo neste lote: <strong>{props.ownAlias}</strong></span>{' '}
          <ContextHelp label="Pseudônimo" text={HELP.alias} />
        </p>
      )}
      {viewer === 'bidder' && room.phase === 'ended' && props.lastOwnBidCents !== null && (
        <p className="bid-last-own">
          Seu último lance: <strong>{formatCents(props.lastOwnBidCents)}</strong>
        </p>
      )}

      {viewer === 'bidder' && (
        <div className="bid-wallet">
          {props.wallet.status === 'ready' && (
            <p>
              <span>Saldo disponível: <strong>{formatCents(props.wallet.data.available_balance_cents)}</strong></span>{' '}
              <ContextHelp label="Saldo disponível" text={HELP.available} />
            </p>
          )}
          {(props.walletStale || props.wallet.status === 'failed') && (
            <p className="muted">Não foi possível carregar a carteira.</p>
          )}
        </div>
      )}

      {viewer === 'checking' && (
        <p role="status" className="muted">
          Verificando sua sessão…
        </p>
      )}
      {viewer === 'visitor' && live && (
        <AppLink
          to="/login"
          state={{ returnTo: `/lots/${props.lotId}` }}
          className="button button-primary"
        >
          Entrar para dar lance
        </AppLink>
      )}
      {viewer === 'auctioneer' && (
        <p className="muted">
          Sua conta é de leiloeiro: você acompanha o lote, mas não dá lances.
        </p>
      )}
      {viewer === 'bidder' && live && (
        <BidForm
          amountText={props.amountText}
          fieldError={props.fieldError}
          submitting={props.submitting}
          blocked={props.unresolvedBid}
          minimumCents={overlay ? null : room.minimum_next_bid_cents}
          updating={overlay}
          inputRef={props.inputRef}
          onChange={props.onAmountChange}
          onSubmit={props.onSubmit}
        />
      )}

      {/* Região sempre montada: o leitor de tela anuncia a mudança de conteúdo. */}
      <div className="bid-notices">
        <p role="status" className={`bid-notice bid-notice-${props.notice?.kind ?? 'none'}`}>
          {props.notice !== null && props.notice.kind !== 'error' && (
            <>
              <span aria-hidden="true">{props.notice.kind === 'success' ? '✓ ' : '! '}</span>
              {props.notice.text}
            </>
          )}
          {props.submitting && 'Enviando lance…'}
        </p>
        {props.notice !== null && props.notice.kind === 'error' && (
          <p role="alert" className="bid-notice bid-notice-error">
            <span aria-hidden="true">✕ </span>
            {props.notice.text}{' '}
            {props.notice.walletLink && (
              <AppLink to="/bidder/wallet">Ir para a carteira</AppLink>
            )}
          </p>
        )}
        {props.acceptedSyncFailed && (
          <p role="alert" className="bid-notice bid-notice-uncertain">
            Lance aceito, mas não foi possível atualizar a sala.
          </p>
        )}
      </div>


    </section>
  )
}

export default LotBidPanel

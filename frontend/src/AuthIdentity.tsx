import AtrioMark from './AtrioMark'

export default function AuthIdentity() {
  return <div className="auth-identity" aria-hidden="true">
    <AtrioMark size={28} />
    <span>ÁTRIO <small>Leilões de Arte</small></span>
  </div>
}

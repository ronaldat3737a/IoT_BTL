import { ClipboardCheck } from 'lucide-react'
import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import { Button, ErrorNote, TextField } from '../components/ui'
import { useAuth } from '../contexts/auth-context'

export default function LoginPage() {
  const { user, login } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/dashboard" replace />

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await login(email, password)
    } catch (caught) {
      setError(caught.message)
      setBusy(false)
    }
  }

  return (
    <main className="login-layout">
      <div className="login-banner">
        <span className="brand-mark size-11"><ClipboardCheck aria-hidden="true" className="size-6" /></span>
        <h1 className="login-banner-title">Điểm danh<br />phòng thi</h1>
      </div>
      <div className="login-main">
        <form onSubmit={submit} className="w-full max-w-[24rem] space-y-5">
          <div className="mb-7">
            <h2 className="page-title">Đăng nhập</h2>
            <p className="mt-2 text-sm text-ink-soft">Sử dụng tài khoản giáo viên của bạn.</p>
          </div>
          <TextField
            label="Email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <TextField
            label="Mật khẩu"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <ErrorNote>{error}</ErrorNote>
          <Button type="submit" variant="primary" disabled={busy} className="w-full py-2.5">
            {busy ? 'Đang đăng nhập...' : 'Đăng nhập'}
          </Button>
          <p className="border-t border-rule pt-4 text-xs leading-relaxed text-ink-soft">
            Chưa có tài khoản? Liên hệ quản trị viên để được cấp tài khoản.
          </p>
        </form>
      </div>
    </main>
  )
}

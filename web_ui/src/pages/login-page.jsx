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
    <main className="notebook min-h-screen">
      <div className="mx-auto w-full max-w-[30rem] px-6 pt-[8rem] pb-12">
        <h1 className="text-3xl leading-[4rem] font-semibold text-tim">Điểm danh phòng thi</h1>
        <p className="mb-8 text-sm leading-8 text-ink-soft">Đăng nhập bằng tài khoản giáo viên.</p>
        <form onSubmit={submit} className="space-y-4 rounded-lg bg-sheet p-5 shadow-sm ring-1 ring-rule-strong">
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
          <Button type="submit" variant="primary" disabled={busy} className="w-full py-2">
            {busy ? 'Đang đăng nhập...' : 'Đăng nhập'}
          </Button>
          <p className="text-xs text-ink-soft">
            Chưa có tài khoản? Tài khoản được tạo bằng lệnh quản trị trên server, xem hướng dẫn trong README.
          </p>
        </form>
      </div>
    </main>
  )
}

import { Link } from 'react-router'
import LoginForm from '../components/LoginForm.jsx'
import PublicPage from '../components/PublicPage.jsx'
import { useStore } from '../store.jsx'

// The header follows the Figma frame. The frame's body is empty, so the form card is our own.
export default function LoginPage() {
  const { login } = useStore()
  return (
    <PublicPage title="Log in">
      <LoginForm onSubmit={login} />
      <p className="mt-5 text-center text-sm text-muted">
        New to BuildWise?{' '}
        <Link to="/register" className="font-medium text-action hover:underline">
          Create an account
        </Link>
      </p>
    </PublicPage>
  )
}

import { useForm } from '../lib/useForm.js'
import { validateLogin } from '../lib/validateLogin.js'
import { FormError, TextInput } from './fields.jsx'
import PasswordInput from './PasswordInput.jsx'
import { Button } from './ui.jsx'

export default function LoginForm({ onSubmit }) {
  const { field, handleSubmit, formError, saving } = useForm({
    initial: { email: '', password: '' },
    validate: validateLogin,
    onSubmit,
  })

  return (
    <form onSubmit={handleSubmit} noValidate className="grid gap-5">
      <TextInput {...field('email')} type="email" label="Email" placeholder="you@example.com" autoComplete="email" />
      <PasswordInput
        {...field('password')}
        label="Password"
        placeholder="Enter your password"
        autoComplete="current-password"
      />
      <FormError message={formError} />
      <Button type="submit" disabled={saving}>
        Log in
      </Button>
    </form>
  )
}

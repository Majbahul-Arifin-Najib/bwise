import { Link } from 'react-router'
import { FormError, SelectInput, TextInput } from '../components/fields.jsx'
import PasswordInput from '../components/PasswordInput.jsx'
import PublicPage from '../components/PublicPage.jsx'
import { Button } from '../components/ui.jsx'
import { ACCOUNT_TYPES } from '../data/options.js'
import { useForm } from '../lib/useForm.js'
import { isSellerType, validateRegister } from '../lib/validateRegister.js'
import { useStore } from '../store.jsx'

const LABELS = Object.fromEntries(Object.entries(ACCOUNT_TYPES).map(([id, { label }]) => [label, id]))
const EMPTY = { accountType: '', name: '', area: '', shopAddress: '', email: '', password: '', confirm: '' }

// Not in the Figma file: accounts need a way to sign up, so this follows the login card.
export default function RegisterPage() {
  const { register } = useStore()
  const { values, setValue, field, handleSubmit, formError, saving } = useForm({
    initial: EMPTY,
    validate: validateRegister,
    onSubmit: ({ confirm, ...form }) => register(form),
  })
  const isSeller = isSellerType(values.accountType)

  return (
    <PublicPage title="Create an account">
      <form onSubmit={handleSubmit} noValidate className="grid gap-5">
        <SelectInput
          {...field('accountType')}
          value={ACCOUNT_TYPES[values.accountType]?.label ?? ''}
          onChange={(event) => setValue('accountType', LABELS[event.target.value])}
          label="Account type"
          required
          placeholder="Select account type"
          options={Object.keys(LABELS)}
        />
        <TextInput
          {...field('name')}
          label={isSeller ? 'Shop name' : 'Name'}
          required
          maxLength={100}
          autoComplete={isSeller ? 'organization' : 'name'}
        />
        {isSeller && (
          <>
            <TextInput {...field('shopAddress')} label="Shop address" required maxLength={200} autoComplete="street-address" />
            <TextInput {...field('area')} label="Area" required maxLength={100} placeholder="e.g. Mirpur 10" />
          </>
        )}
        <TextInput {...field('email')} type="email" label="Email" required placeholder="you@example.com" autoComplete="email" />
        <PasswordInput {...field('password')} label="Password" required hint="At least 8 characters." autoComplete="new-password" />
        <PasswordInput {...field('confirm')} label="Confirm password" required autoComplete="new-password" />
        <FormError message={formError} />
        <Button type="submit" disabled={saving}>
          Create account
        </Button>
      </form>
      <p className="mt-5 text-center text-sm text-muted">
        Already have an account?{' '}
        <Link to="/login" className="font-medium text-action hover:underline">
          Log in
        </Link>
      </p>
    </PublicPage>
  )
}

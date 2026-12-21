import { useState } from 'react'
import { TextInput } from './fields.jsx'

export default function PasswordInput(props) {
  const [shown, setShown] = useState(false)
  return (
    <TextInput
      {...props}
      type={shown ? 'text' : 'password'}
      trailing={
        <button
          type="button"
          onClick={() => setShown((prev) => !prev)}
          aria-label={shown ? 'Hide password' : 'Show password'}
          className="absolute inset-y-0 right-0 rounded-r-lg px-3.5 text-sm font-medium text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-action"
        >
          {shown ? 'Hide' : 'Show'}
        </button>
      }
    />
  )
}

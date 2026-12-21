import { useState } from 'react'

/**
 * Form state with validation. An error shows once a filled-in field loses focus,
 * or for every field after a failed submit, and clears as soon as it is fixed.
 * `onSubmit` may be async; errors the server reports are shown the same way.
 */
export function useForm({ initial, validate, onSubmit }) {
  const [values, setValues] = useState(initial)
  const [touched, setTouched] = useState({})
  const [submitted, setSubmitted] = useState(false)
  const [serverErrors, setServerErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)
  const errors = validate(values)

  const setValue = (name, value) => {
    setValues((prev) => ({ ...prev, [name]: value }))
    setServerErrors((prev) => ({ ...prev, [name]: undefined }))
  }

  const field = (name) => ({
    id: name,
    name,
    value: values[name],
    error: (submitted || touched[name] ? errors[name] : undefined) ?? serverErrors[name],
    onChange: (event) => setValue(name, event.target.value),
    onBlur: (event) => {
      if (event.target.value) setTouched((prev) => ({ ...prev, [name]: true }))
    },
  })

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (saving) return
    const form = event.currentTarget
    const focusFirst = (problems) =>
      [...form.elements].find((element) => problems[element.name])?.focus()

    if (Object.keys(errors).length) {
      setSubmitted(true)
      focusFirst(errors)
      return
    }
    setSaving(true)
    setFormError('')
    try {
      await onSubmit(values)
    } catch (error) {
      setFormError(error.message)
      setServerErrors(error.fields ?? {})
      focusFirst(error.fields ?? {})
    } finally {
      setSaving(false)
    }
  }

  return { values, setValue, field, handleSubmit, formError, saving }
}

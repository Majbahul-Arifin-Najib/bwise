import { Trash2 } from 'lucide-react'
import { useForm } from '../lib/useForm.js'
import Dialog, { DialogFooter } from './Dialog.jsx'
import { FormError } from './fields.jsx'
import { Button } from './ui.jsx'

const noErrors = () => ({})

function RemoveForm({ onCancel, onConfirm }) {
  const { handleSubmit, formError, saving } = useForm({
    initial: {},
    validate: noErrors,
    onSubmit: onConfirm,
  })
  return (
    <form onSubmit={handleSubmit}>
      <div className="px-6 pt-4 sm:px-7">
        <FormError message={formError} />
      </div>
      <DialogFooter>
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
        <Button variant="danger" type="submit" icon={Trash2} disabled={saving}>
          Remove Product
        </Button>
      </DialogFooter>
    </form>
  )
}

// Not in the design: it asks first because removing a product cannot be undone.
export default function RemoveProductDialog({ product, onClose, onConfirm }) {
  return (
    <Dialog
      open={Boolean(product)}
      onClose={onClose}
      title="Remove this product?"
      text={`${product?.name} will be removed from your shop and buyers will no longer see it. If you will sell it again later, set stock to Out of stock instead.`}
    >
      <RemoveForm onCancel={onClose} onConfirm={() => onConfirm(product)} />
    </Dialog>
  )
}

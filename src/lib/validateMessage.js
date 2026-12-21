const MAX_MESSAGE = 2000

export function validateMessage({ body, projectId }) {
  const errors = {}
  if (projectId === '') errors.projectId = 'Select a project.'
  if (!body.trim()) errors.body = 'Write a message.'
  else if (body.trim().length > MAX_MESSAGE)
    errors.body = `Message must be ${MAX_MESSAGE} characters or fewer.`
  return errors
}

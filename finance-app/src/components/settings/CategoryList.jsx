import { useState } from 'react'
import { useLanguage } from '../../context/LanguageContext'
import { useAddCategory, useCategories, useDeleteCategory } from '../../hooks/useApi'
import { useToast } from '../Toast'

/** Add and delete your own categories */
const CategoryList = () => {
  const { t } = useLanguage()
  const { showToast } = useToast()
  const { data: categories = { standard: [], custom: [] }, isLoading } = useCategories()
  const addCategory = useAddCategory()
  const deleteCategory = useDeleteCategory()
  const [name, setName] = useState('')

  const handleAdd = async (e) => {
    e.preventDefault()
    if (!name.trim()) return
    try {
      await addCategory.mutateAsync({ name })
      setName('')
      showToast('Category added successfully', 'success')
    } catch (error) {
      showToast(error.response?.data?.error || 'Failed to add category', 'error')
    }
  }

  const handleDelete = async (id) => {
    if (!window.confirm(t('Delete this category?'))) return
    try {
      await deleteCategory.mutateAsync(id)
      showToast('Category deleted', 'success')
    } catch {
      showToast('Failed to delete category', 'error')
    }
  }

  return (
    <div className="category-list">
      <form onSubmit={handleAdd}>
        <input type="text" value={name} onChange={(e) => setName(e.target.value)} placeholder={t('Category name (e.g., Subscription, Hobby)')} aria-label={t('Category name')} maxLength={50} />
        <button type="submit" className="dash-primary-btn" disabled={addCategory.isPending || !name.trim()}>{t('Add')}</button>
      </form>
      <h3>{t('Custom Categories')}</h3>
      {categories.custom.length === 0 ? <p>{isLoading ? t('Loading categories...') : t('No custom categories yet.')}</p> : (
        <ul>
          {categories.custom.map(category => (
            <li key={category.id}>
              {category.name}
              <button type="button" className="icon-button" onClick={() => handleDelete(category.id)} aria-label={t('Delete {0}', [category.name])}><i className="fas fa-trash" aria-hidden="true"></i></button>
            </li>
          ))}
        </ul>
      )}
      <h3>{t('Standard Categories')}</h3>
      <p>{categories.standard.map(category => t(category)).join(', ')}</p>
    </div>
  )
}

export default CategoryList

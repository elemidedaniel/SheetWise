import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ACTIVE_DATASET_KEY } from '../constants'
import { useDatasets } from './queries'

// The dataset the user is working on: from ?dataset= in the URL, else the last used one,
// else the most recent upload.
export function useActiveDataset() {
  const [params, setParams] = useSearchParams()
  const { data, isLoading } = useDatasets({ limit: 200 })
  const items = data?.items || []
  const fromUrl = params.get('dataset')
  const [stored, setStored] = useState(() => {
    try {
      return localStorage.getItem(ACTIVE_DATASET_KEY)
    } catch {
      return null
    }
  })

  const valid = (v) => (v && /^\d+$/.test(String(v)) ? String(v) : null)
  let id = valid(fromUrl) || valid(stored)
  if (items.length && !items.some((d) => String(d.id) === String(id))) id = String(items[0].id)
  if (!items.length && !isLoading) id = null

  useEffect(() => {
    if (id) {
      try {
        localStorage.setItem(ACTIVE_DATASET_KEY, id)
      } catch {
        /* ignore */
      }
    }
  }, [id])

  const select = useCallback(
    (newId) => {
      setStored(String(newId))
      const next = new URLSearchParams(params)
      next.set('dataset', newId)
      next.delete('conversation')
      next.delete('analysis')
      setParams(next, { replace: true })
    },
    [params, setParams],
  )

  return { datasetId: id ? Number(id) : null, datasets: items, isLoading, select }
}

import Papa from 'papaparse'
import type { ParsedCsvMetadata } from '../types'

export function normalizeColumnName(name: string): string {
  return name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
}

export function isAttackLabel(label: string): boolean {
  const trimmed = label.trim().toLowerCase()
  return trimmed.length > 0 && trimmed !== 'benign'
}

export function isBenignLabel(label: string): boolean {
  return label.trim().toLowerCase() === 'benign'
}

export function parseCsvMetadata(file: File): Promise<ParsedCsvMetadata> {
  return new Promise((resolve, reject) => {
    Papa.parse<Record<string, unknown>>(file, {
      header: true,
      skipEmptyLines: true,
      complete: (results) => {
        const fields = results.meta.fields ?? []
        const rawByNormalized = new Map<string, string>()
        for (const field of fields) {
          const norm = normalizeColumnName(field)
          if (norm && !rawByNormalized.has(norm)) {
            rawByNormalized.set(norm, field)
          }
        }

        const labelField = rawByNormalized.get('label')
        const familyField = rawByNormalized.get('family')
        const labelsByRow: string[] = []
        const familiesByRow: string[] = []

        for (const row of results.data) {
          if (labelField !== undefined) {
            const val = row[labelField]
            labelsByRow.push(val == null ? '' : String(val).trim())
          }
          if (familyField !== undefined) {
            const val = row[familyField]
            familiesByRow.push(val == null ? '' : String(val).trim())
          }
        }

        resolve({
          rowCount: results.data.length,
          hasLabel: labelField !== undefined,
          hasFamily: familyField !== undefined,
          labelsByRow,
          familiesByRow,
        })
      },
      error: (err) => {
        reject(new Error(err.message || 'Failed to parse CSV in browser'))
      },
    })
  })
}

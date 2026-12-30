import curriculum from '../data/dailyPractice.json' with { type: 'json' }

export function practiceForDate(isoDate) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(isoDate)) return null
  const date = new Date(isoDate + 'T00:00:00Z')
  if (Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== isoDate) return null
  const start = Date.parse(curriculum.cycleStart + 'T00:00:00Z')
  const delta = Math.round((date.getTime() - start) / 86400000)
  const length = curriculum.items.length
  const index = ((delta % length) + length) % length
  return curriculum.items[index]
}

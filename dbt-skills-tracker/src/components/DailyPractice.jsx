import { Card } from './Card.jsx'
import { useI18n } from '../lib/i18n.jsx'
import { practiceForDate } from '../lib/dailyPractice.js'

export function DailyPractice({ date }) {
  const { lang } = useI18n()
  const item = practiceForDate(date)
  if (!item) return null
  const ru = lang === 'ru'
  const text = (value) => value[lang] ?? value.ru
  return (
    <Card title={ru ? 'Практика дня с Туманчиком' : 'Daily practice'}>
      <div className="space-y-2">
        <h3 className="text-sm font-semibold">{text(item.title)}</h3>
        <p className="text-sm">{text(item.practice)}</p>
        <details className="text-sm">
          <summary className="cursor-pointer app-text-muted">
            {ru ? 'Если сегодня мало сил' : 'Low-energy alternative'}
          </summary>
          <p className="mt-2">{text(item.lowEnergy)}</p>
        </details>
        <p className="app-text-muted break-words text-xs">
          {ru ? 'Раздатка: ' : 'Course handout: '}{item.source}
        </p>
      </div>
    </Card>
  )
}

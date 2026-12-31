import { Link } from 'react-router-dom'
import { getDaysInMonth } from 'date-fns'
import { useLanguage } from '../context/LanguageContext'

const TALLEST = 4 // Times the even pace. One big bill would flatten every other day.

/** Puts a figure into a translated sentence: "{amount} left to spend this month" */
const Sentence = ({ text, amount }) => {
  const [before, after] = text.split('{amount}')
  return <>{before}<strong key={amount} className="private roll" style={{ '--length': String(amount).length }}>{amount}</strong>{after}</>
}

/**
 * One mark for each day of the month: what was spent on the days so far, and what is left
 * for each of the days to come. The line is the pace that makes the budget last.
 */
const DayStrip = ({ days, today, daily, pace, perDay, label, money, todayLabel }) => {
  const top = pace * TALLEST
  const height = (amount) => `${Math.min(amount / top, 1) * 100}%`
  return (
    <div className="day-strip" role="img" aria-label={label}>
      <div className="day-strip-pace" style={{ bottom: height(pace) }}></div>
      {Array.from({ length: days }, (_, index) => {
        const day = index + 1
        const spent = daily[index] || 0
        const isAhead = day > today
        const kind = isAhead ? 'ahead' : day === today ? 'today' : ''
        return (
          <div key={day} className={`day ${kind}`} title={isAhead ? undefined : `${day}: ${money(spent)}`}>
            <span className={`${spent > top ? 'cut' : ''}`} style={{ height: height(isAhead ? perDay : spent), '--i': index }}></span>
            <small>{day === today ? todayLabel : day === 1 || day === days || (day % 5 === 0 && day < days - 1) ? day : ''}</small>
          </div>
        )
      })}
    </div>
  )
}

/** What is left of this month's budget. `daily` holds the spending of each day so far, from the 1st. */
const MonthHero = ({ budget, spent, daily = [], money, editable = true, today = new Date() }) => {
  const { t } = useLanguage()

  if (!(budget > 0)) {
    return (
      <section className="month-hero" aria-label={t('monthly_budget')}>
        <h2><Sentence text={t('spent_this_month')} amount={money(spent)} /></h2>
        <p>{t('no_budget_yet')} <Link to="/budget">{t('set_budget')}</Link></p>
      </section>
    )
  }

  const days = getDaysInMonth(today)
  const day = today.getDate()
  const daysLeft = days - day + 1 // today included
  const left = budget - spent
  const isOver = left < 0
  const spentOfBudget = t('spent_of_budget').replace('{spent}', money(spent)).replace('{budget}', money(budget))

  return (
    <section className={`month-hero ${isOver ? 'over' : ''}`} aria-label={t('monthly_budget')}>
      <div className="month-hero-top">
        <h2><Sentence text={t(isOver ? 'over_budget_by' : 'left_to_spend')} amount={money(Math.abs(left))} /></h2>
        {editable && <Link to="/budget">{t('edit_budget')}</Link>}
      </div>
      <DayStrip
        days={days} today={day} daily={daily} pace={budget / days} perDay={Math.max(left, 0) / daysLeft}
        label={spentOfBudget} money={money} todayLabel={t('today')}
      />
      <p className="month-hero-notes">
        <span className="private">{spentOfBudget}</span>
        <span>
          {t(daysLeft === 1 ? 'last_day' : 'days_to_go').replace('{days}', daysLeft)}
          {!isOver && daysLeft > 1 && <span className="private">, {t('amount_a_day').replace('{amount}', money(left / daysLeft))}</span>}
        </span>
      </p>
    </section>
  )
}

export default MonthHero

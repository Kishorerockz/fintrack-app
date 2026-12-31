/** A category in the user's language. Their own categories stay as they typed them. */
const categoryText = (name, t) => {
    const key = String(name).toLowerCase()
    const text = t(key)
    return text === key ? name : text
}

const CATEGORY_AT = {
    "You've spent {0} on {1} this month. You usually spend about {2}.": 1,
    '{0} says they paid you {1} for {2}. Check that you got it.': 2,
    '{0} asked you to pay {1} for {2}.': 2,
}

/** The title and message of an alert in the user's language. The server sends its sentences apart from their values. */
export const alertText = (alert, t) => ({
    title: t(alert.title),
    message: !alert.sentences ? alert.message : alert.sentences.map(({ text, values }) => (
        t(text, values.map((value, index) => index === CATEGORY_AT[text] ? categoryText(value, t) : value))
    )).join(' ')
})

/** The page that belongs to an alert, as { text, link }, or null */
export const alertLink = ({ action_url: link, action_label: text }) => link && text ? { text, link } : null

/** [['Today', alerts], ['Earlier', alerts]], without the empty ones. `since` is in seconds. */
export const groupAlerts = (alerts) => {
    const midnight = new Date().setHours(0, 0, 0, 0) / 1000
    return [
        ['Today', alerts.filter(alert => alert.since >= midnight)],
        ['Earlier', alerts.filter(alert => !(alert.since >= midnight))]
    ].filter(([, group]) => group.length)
}

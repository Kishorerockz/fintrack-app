import { Link } from 'react-router-dom'
import { SECTIONS } from '../navigation'
import { useLanguage } from '../context/LanguageContext'

const PAGES = [...SECTIONS.flatMap(section => section.tabs), { to: '/add_expense', key: 'add_expense' }]

/** A button under an AI answer to the page it talks about. Nothing for pages that don't exist. */
const ChatPageLink = ({ to, onClick, replace = false }) => {
    const { t } = useLanguage()
    const page = PAGES.find(p => p.to === to)
    if (!page) return null
    return (
        <Link to={page.to} replace={replace} onClick={onClick} className="btn-quiet chat-page-link">
            {t('open_page')} {t(page.key)} <i className="fas fa-arrow-right" aria-hidden="true"></i>
        </Link>
    )
}

export default ChatPageLink

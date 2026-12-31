import { Link } from 'react-router-dom'
import { useLanguage } from '../context/LanguageContext'

/** Translated text with links in it, written as [text](/page). Each language can then put the link where it belongs. */
const RichText = ({ text }) => {
  const { t } = useLanguage()
  return t(text).split(/(\[[^\]]+\]\([^)]+\))/).map((part, index) => {
    const link = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/)
    return link ? <Link key={index} to={link[2]}>{link[1]}</Link> : part
  })
}

export default RichText

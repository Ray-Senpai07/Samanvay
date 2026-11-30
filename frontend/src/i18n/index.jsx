import { createContext, useContext, useState } from 'react'
import { STRINGS } from './strings.js'

const LangContext = createContext(null)

export function LangProvider({ children }) {
  const [lang, setLangState] = useState(() => localStorage.getItem('samanvay.lang') || 'en')
  const setLang = (l) => {
    setLangState(l)
    localStorage.setItem('samanvay.lang', l)
    document.documentElement.lang = l
  }
  // t('esc.in', { name: 'SP Puri', s: 18 }) -> "Escalates to SP Puri in 18s"
  const t = (key, vars = {}) => {
    const text = STRINGS[lang]?.[key] ?? STRINGS.en[key] ?? key
    return text.replace(/\{(\w+)\}/g, (_, k) => (vars[k] ?? `{${k}}`))
  }
  return <LangContext.Provider value={{ lang, setLang, t }}>{children}</LangContext.Provider>
}

export const useI18n = () => useContext(LangContext)

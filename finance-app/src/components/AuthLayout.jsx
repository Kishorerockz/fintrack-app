import { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import Logo from './Logo';
import '../styles/AuthLayout.css';
import dashboardImg from '../assets/dashboard.png';
import dashboardPhoneImg from '../assets/dashboard_phone.png';
import budgetsImg from '../assets/budgets.png';
import sharedImg from '../assets/shared_workspace.png';
import askImg from '../assets/ai_insights.png';
import { isInstalledApp } from '../lib/installApp'
import { usePageTitle } from '../hooks/usePageTitle'
import { useLanguage } from '../context/LanguageContext'

const FEATURES = [
    {
        title: 'A limit for each category, and a warning before you reach it',
        text: 'Set what you want to spend on food, travel or fun. FinTrack keeps count as you add expenses and tells you when you get close.',
        image: budgetsImg,
        alt: 'Category budgets, each with a bar showing how much is spent'
    },
    {
        title: 'Share the costs that are shared, and nothing else',
        text: 'Make a workspace for your family, flat or trip and split bills with the people in it. They only see the expenses you choose to share.',
        image: sharedImg,
        alt: 'A shared workspace with everyone’s expenses and totals'
    },
    {
        title: 'Ask about your own money',
        text: 'Ask where you can cut back or whether you can afford something. Google Gemini answers from your own numbers, only when you ask.',
        image: askImg,
        alt: 'The AI Insights page with example questions'
    }
];

const ALSO = [
    ['Receipts', 'Take a photo and the expense fills itself in.'],
    ['Payments from your phone', "Your phone passes on your bank's messages, and UPI payments appear by themselves."],
    ['Bills and EMIs', 'See what is due next and mark it paid.'],
    ['Net worth', 'Accounts, savings and investments, minus debts.'],
    ['Bank statements', 'Import a CSV file from your bank.'],
    ['On your home screen', 'Install FinTrack on your phone or computer, free.'],
    ['Reports', 'Download your data as PDF or CSV.'],
    ['Your language', 'English, தமிழ் and हिंदी.']
];

const AuthLayout = ({ children, title, subtitle }) => {
    const { t } = useLanguage()
    usePageTitle(['/', '/login'].includes(useLocation().pathname) ? null : title);
    const location = useLocation();
    const [isMobileFormVisible, setIsMobileFormVisible] = useState(() => {
        const searchParams = new URLSearchParams(location.search);
        // The installed app opens on the form: whoever has it doesn't need the homepage
        if (searchParams.get('auth_sheet') === 'open' || isInstalledApp()) {
            return true;
        }

        // Auto-open form sheet for specific auth pages
        if (location.pathname !== '/' && location.pathname !== '/login') {
            return true;
        }

        return sessionStorage.getItem('authSheetOpen') === 'true';
    });

    // Persist form visibility across auth page navigation on mobile
    useEffect(() => {
        sessionStorage.setItem('authSheetOpen', isMobileFormVisible);
    }, [isMobileFormVisible]);

    // Ensure it opens if route changes while mounted
    useEffect(() => {
        if (location.pathname !== '/' && location.pathname !== '/login') {
            setIsMobileFormVisible(true);
        }
    }, [location.pathname]);

    const openForm = () => {
        window.scrollTo({ top: 0 });
        setIsMobileFormVisible(true);
    };

    return (
        <div className="landing">
            <div className="landing-top">
                <div className="landing-hero">
                    <div className="landing-brand">
                        <Logo size={32} /> FinTrack
                    </div>
                    <h1>{t('Know what you can still spend this month')}</h1>
                    <p>{t('Your accounts, bills and budgets in one place, with one number at the top: what is left.')}</p>
                    <button className="landing-cta landing-cta-top" onClick={openForm}>{t('Log in or sign up')}</button>
                    <picture>
                        <source media="(max-width: 600px)" srcSet={dashboardPhoneImg} />
                        <img src={dashboardImg} alt={t('The FinTrack dashboard, showing what is left to spend this month')} fetchpriority="high" />
                    </picture>
                </div>

                <div className={`landing-form ${isMobileFormVisible ? 'open' : ''}`}>
                    <button className="landing-form-close" onClick={() => setIsMobileFormVisible(false)} aria-label={t('Close')}>
                        <i className="fas fa-chevron-down" aria-hidden="true"></i>
                    </button>
                    <div className="landing-form-inner">
                        {title && <h2>{t(title)}</h2>}
                        {subtitle && <p className="landing-form-subtitle">{t(subtitle)}</p>}
                        {children}
                        <nav className="landing-links" aria-label={t('About FinTrack')}>
                            {!isInstalledApp() && <Link to="/get-app">{t('Get the app')}</Link>}
                            <Link to="/privacy">{t('Privacy')}</Link>
                            <Link to="/terms">{t('Terms')}</Link>
                            <Link to="/contact">{t('Support')}</Link>
                        </nav>
                    </div>
                </div>
            </div>

            {FEATURES.map(({ title, text, image, alt }) => (
                <section key={title} className="landing-feature">
                    <div>
                        <h2>{t(title)}</h2>
                        <p>{t(text)}</p>
                    </div>
                    <img src={image} alt={t(alt)} loading="lazy" />
                </section>
            ))}

            <section className="landing-also">
                <h2>{t('Also in FinTrack')}</h2>
                <dl>
                    {ALSO.map(([name, text]) => <div key={name}><dt>{t(name)}</dt><dd>{t(text)}</dd></div>)}
                </dl>
            </section>

            <footer className="landing-footer">
                <span>© {new Date().getFullYear()} FinTrack</span>
                <button className="landing-cta" onClick={openForm}>{t('Log in or sign up')}</button>
            </footer>
        </div>
    );
};

export default AuthLayout;

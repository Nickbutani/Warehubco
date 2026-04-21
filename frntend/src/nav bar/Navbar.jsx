import { useState, useEffect } from 'react';
import './Navbar.css';

const categories = ['All', 'Electronics', 'Fashion', 'Home', 'Books', 'Toys'];
const NAV_LINKS = ['Deals', 'New Arrivals', 'Brands', 'Gift Cards'];

export default function Navbar() {
  const [category, setCategory] = useState('All');
  const [query, setQuery] = useState('');
  const [scrolled, setScrolled] = useState(false);
  const [catOpen, setCatOpen] = useState(false);
  const [cartPulse, setCartPulse] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 10);
    window.addEventListener('scroll', onScroll);
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const handleCart = () => {
    setCartPulse(true);
    setTimeout(() => setCartPulse(false), 600);
  };

  return (
    <>
      <nav className={`nav-root${scrolled ? ' scrolled' : ''}`}>
        <div className="nav-top">
          <a className="logo" href="#">
            <div className="logo-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="#0a0e1a" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <rect x="2" y="7" width="20" height="14" rx="2" />
                <path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2" />
              </svg>
            </div>
            <span className="logo-wordmark">Ware<span>hub</span></span>
          </a>

          <div className="search-wrap">
            <div className="search-bar">
              <div className="cat-wrap">
                <button
                  className={`cat-btn${catOpen ? ' open' : ''}`}
                  onClick={() => setCatOpen(o => !o)}
                  onBlur={() => setTimeout(() => setCatOpen(false), 150)}
                >
                  {category}
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                    <polyline points="6 9 12 15 18 9" />
                  </svg>
                </button>

                {catOpen && (
                  <div className="cat-dropdown">
                    {categories.map(c => (
                      <button
                        key={c}
                        className={`cat-item${c === category ? ' active' : ''}`}
                        onMouseDown={() => {
                          setCategory(c);
                          setCatOpen(false);
                        }}
                      >
                        {c}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <input
                className="search-input"
                value={query}
                onChange={e => setQuery(e.target.value)}
                placeholder={`Search in ${category}…`}
              />

              <button className="search-btn" aria-label="search">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="11" cy="11" r="8" />
                  <line x1="21" y1="21" x2="16.65" y2="16.65" />
                </svg>
              </button>
            </div>
          </div>

          <div className="nav-actions">
            <button className="nav-action-btn">
              <span className="label-top">Hello, Sign in</span>
              <span className="label-bold">Account & Lists ▾</span>
            </button>

            <button className="nav-action-btn">
              <span className="label-top">Returns &</span>
              <span className="label-bold">Orders</span>
            </button>

            <button
              className={`cart-btn${cartPulse ? ' pulse' : ''}`}
              onClick={handleCart}
            >
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="9" cy="21" r="1" />
                <circle cx="20" cy="21" r="1" />
                <path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6" />
              </svg>
              Cart
              <span className="cart-badge">2</span>
            </button>
          </div>
        </div>

        <div className="nav-divider" />

        <div className="nav-bottom">
          <button className="bottom-link hot">Today's Deals</button>
          {NAV_LINKS.map(l => (
            <button key={l} className="bottom-link">{l}</button>
          ))}
          <button className="bottom-link">Customer Service</button>
          <button className="bottom-link">Registry</button>

          <button className="location-pill">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" />
              <circle cx="12" cy="10" r="3" />
            </svg>
            Deliver to Scranton 18501
          </button>
        </div>
      </nav>
    </>
  );
}

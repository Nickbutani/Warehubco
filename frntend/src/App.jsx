import Navbar from './nav bar/Navbar';
import products from './products';

const StarRating = ({ value = 4 }) => (
  <div style={{ display: 'flex', gap: 2, marginBottom: 10 }}>
    {[1, 2, 3, 4, 5].map(i => (
      <span key={i} style={{ fontSize: 12, color: i <= value ? '#E24B4A' : '#d1d0cb' }}>★</span>
    ))}
  </div>
);

const ProductCard = ({ product }) => (
  <div
    className="product-card"
    style={{
      width: 240,
      background: '#fff',
      border: '0.5px solid #e8e6df',
      borderRadius: 12,
      overflow: 'hidden',
      cursor: 'pointer',
      transition: 'border-color .2s, transform .2s',
    }}
    onMouseEnter={e => {
      e.currentTarget.style.transform = 'translateY(-3px)';
      e.currentTarget.style.borderColor = '#aaa';
      e.currentTarget.querySelector('.img-overlay').style.opacity = '1';
      e.currentTarget.querySelector('.cart-btn').style.background = '#111';
      e.currentTarget.querySelector('.cart-btn').style.color = '#fff';
      e.currentTarget.querySelector('.product-img').style.transform = 'scale(1.04)';
    }}
    onMouseLeave={e => {
      e.currentTarget.style.transform = 'translateY(0)';
      e.currentTarget.style.borderColor = '#e8e6df';
      e.currentTarget.querySelector('.img-overlay').style.opacity = '0';
      e.currentTarget.querySelector('.cart-btn').style.background = 'transparent';
      e.currentTarget.querySelector('.cart-btn').style.color = '#111';
      e.currentTarget.querySelector('.product-img').style.transform = 'scale(1)';
    }}
  >
    {/* Image */}
    <div style={{ position: 'relative', width: '100%', height: 180, overflow: 'hidden', background: '#f5f4f0' }}>
      <img
        className="product-img"
        src={product.image}
        alt={product.name}
        style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block', transition: 'transform .3s' }}
      />

      {/* Hover overlay buttons */}
      <div
        className="img-overlay"
        style={{
          position: 'absolute', inset: 0,
          display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8,
          opacity: 0, transition: 'opacity .2s',
          background: 'rgba(0,0,0,0.07)',
        }}
      >
        {[{ label: '♡', title: 'Wishlist' }, { label: '⊕', title: 'Quick view' }].map(btn => (
          <button
            key={btn.title}
            title={btn.title}
            style={{
              width: 36, height: 36, borderRadius: '50%',
              border: '0.5px solid rgba(0,0,0,0.15)',
              background: '#fff', cursor: 'pointer',
              fontSize: 14, display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}
          >
            {btn.label}
          </button>
        ))}
      </div>

      {/* Optional badge */}
      {product.badge && (
        <div style={{
          position: 'absolute', top: 12, left: 12,
          fontFamily: 'sans-serif', fontSize: 11, fontWeight: 500,
          padding: '4px 10px', borderRadius: 99,
          background: product.badge === 'New' ? '#EEEDFE' : '#E1F5EE',
          color: product.badge === 'New' ? '#3C3489' : '#085041',
          letterSpacing: '.03em', textTransform: 'uppercase',
        }}>
          {product.badge}
        </div>
      )}
    </div>

    {/* Body */}
    <div style={{ padding: '14px 16px 16px' }}>
      <div style={{ fontFamily: 'sans-serif', fontSize: 11, color: '#999', textTransform: 'uppercase', letterSpacing: '.08em', marginBottom: 6 }}>
        {product.category}
      </div>

      <h3 style={{ fontFamily: 'Georgia, serif', fontSize: 18, fontWeight: 400, color: '#111', lineHeight: 1.25, marginBottom: 8 }}>
        {product.name}
      </h3>

      <StarRating value={product.rating ?? 4} />

      <p style={{
        fontFamily: 'sans-serif', fontSize: 13, color: '#666', lineHeight: 1.5, marginBottom: 14,
        display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden',
      }}>
        {product.description}
      </p>

      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
        <div style={{ fontFamily: 'Georgia, serif', fontSize: 22, color: '#111' }}>
          ${product.price.toFixed(0)}
        </div>
        <button
          className="cart-btn"
          style={{
            fontFamily: 'sans-serif', fontSize: 12, fontWeight: 500,
            padding: '8px 14px', borderRadius: 8,
            border: '0.5px solid #ccc', background: 'transparent', color: '#111',
            cursor: 'pointer', transition: 'background .18s, color .18s', whiteSpace: 'nowrap',
          }}
        >
          Add to cart
        </button>
      </div>
    </div>
  </div>
);

export default function App() {
  return (
    <>
      <Navbar />
      <main style={{ maxWidth: 1100, margin: '40px auto', padding: 16 }}>
        <h2 style={{ marginBottom: 24, fontFamily: 'Georgia, serif', fontWeight: 400, fontSize: 28 }}>
          Featured Products
        </h2>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 24 }}>
          {products.map(product => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      </main>
    </>
  );
}
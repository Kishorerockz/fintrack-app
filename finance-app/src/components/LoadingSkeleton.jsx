/**
 * Loading Skeleton Components
 * Provides better UX during data loading
 */

import './LoadingSkeleton.css'

export const CardSkeleton = () => (
  <div className="skeleton-card">
    <div className="skeleton skeleton-title"></div>
    <div className="skeleton skeleton-text"></div>
    <div className="skeleton skeleton-text" style={{ width: '80%' }}></div>
  </div>
)

export const DashboardSkeleton = () => (
  <div className="skeleton-container">
    <div className="skeleton-header">
      <div className="skeleton skeleton-title" style={{ width: '200px' }}></div>
      <div className="skeleton skeleton-text" style={{ width: '150px' }}></div>
    </div>

    <div className="skeleton-stats-grid">
      {[1, 2, 3, 4].map((i) => (
        <div key={i} className="skeleton-card">
          <div className="skeleton skeleton-text" style={{ width: '100px' }}></div>
          <div className="skeleton skeleton-title" style={{ width: '120px', height: '32px' }}></div>
        </div>
      ))}
    </div>

    <div className="skeleton-chart">
      <div className="skeleton skeleton-chart-bar"></div>
    </div>
  </div>
)

export const TableSkeleton = ({ rows = 5 }) => (
  <div className="skeleton-table">
    <div className="skeleton-table-header">
      {[1, 2, 3, 4].map((i) => (
        <div key={i} className="skeleton skeleton-text" style={{ width: '80px' }}></div>
      ))}
    </div>
    {Array.from({ length: rows }).map((_, i) => (
      <div key={i} className="skeleton-table-row">
        {[1, 2, 3, 4].map((j) => (
          <div key={j} className="skeleton skeleton-text"></div>
        ))}
      </div>
    ))}
  </div>
)

export const ListSkeleton = ({ items = 5 }) => (
  <div className="skeleton-list">
    {Array.from({ length: items }).map((_, i) => (
      <div key={i} className="skeleton-list-item">
        <div className="skeleton skeleton-avatar"></div>
        <div style={{ flex: 1 }}>
          <div className="skeleton skeleton-text" style={{ width: '60%' }}></div>
          <div className="skeleton skeleton-text" style={{ width: '40%', height: '12px' }}></div>
        </div>
      </div>
    ))}
  </div>
)

export const FormSkeleton = () => (
  <div className="skeleton-form">
    {[1, 2, 3, 4].map((i) => (
      <div key={i} className="skeleton-form-field">
        <div className="skeleton skeleton-text" style={{ width: '100px', height: '16px', marginBottom: '8px' }}></div>
        <div className="skeleton skeleton-input" style={{ height: '45px', borderRadius: '4px' }}></div>
      </div>
    ))}
    <div className="skeleton" style={{ width: '100%', height: '50px', borderRadius: '4px', marginTop: '20px' }}></div>
  </div>
)

// Inline loading spinner
export const LoadingSpinner = ({ size = 'medium' }) => {
  const sizeMap = {
    small: '20px',
    medium: '40px',
    large: '60px'
  }

  return (
    <div className="loading-spinner-container">
      <div
        className="loading-spinner"
        style={{
          width: sizeMap[size],
          height: sizeMap[size]
        }}
      ></div>
    </div>
  )
}

export const GridSkeleton = ({ items = 6 }) => (
  <div className="skeleton-grid">
    {Array.from({ length: items }).map((_, i) => (
      <div key={i} className="skeleton-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '16px' }}>
          <div style={{ display: 'flex', gap: '12px' }}>
            <div className="skeleton" style={{ width: '40px', height: '40px', borderRadius: '4px' }}></div>
            <div>
              <div className="skeleton skeleton-text" style={{ width: '80px', marginBottom: '4px' }}></div>
              <div className="skeleton skeleton-text" style={{ width: '50px', height: '10px' }}></div>
            </div>
          </div>
          <div className="skeleton" style={{ width: '60px', height: '20px', borderRadius: '4px' }}></div>
        </div>
        <div className="skeleton skeleton-title" style={{ width: '120px', height: '32px', margin: '16px auto' }}></div>
        <div className="skeleton skeleton-text" style={{ width: '100%' }}></div>
      </div>
    ))}
  </div>
)

export const TodoSkeleton = ({ items = 4 }) => (
  <div className="skeleton-list">
    {Array.from({ length: items }).map((_, i) => (
      <div key={i} className="skeleton-list-item" style={{ padding: '20px' }}>
        <div className="skeleton" style={{ width: '24px', height: '24px', borderRadius: '6px' }}></div>
        <div style={{ flex: 1, marginLeft: '16px' }}>
          <div className="skeleton skeleton-text" style={{ width: '40%' }}></div>
          <div className="skeleton skeleton-text" style={{ width: '20%', height: '10px' }}></div>
        </div>
        <div className="skeleton" style={{ width: '80px', height: '24px', borderRadius: '4px' }}></div>
      </div>
    ))}
  </div>
)

export const SettleSkeleton = ({ items = 3 }) => (
  <div className="skeleton-column">
    <div style={{ display: 'flex', gap: '20px', marginBottom: '30px' }}>
      <div className="skeleton-card" style={{ flex: 1, height: '100px' }}></div>
      <div className="skeleton-card" style={{ flex: 1, height: '100px' }}></div>
    </div>
    {Array.from({ length: items }).map((_, i) => (
      <div key={i} className="skeleton-card" style={{ marginBottom: '12px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '15px' }}>
          <div className="skeleton skeleton-avatar"></div>
          <div>
            <div className="skeleton skeleton-text" style={{ width: '120px' }}></div>
            <div className="skeleton skeleton-text" style={{ width: '180px', height: '12px' }}></div>
          </div>
        </div>
        <div style={{ display: 'flex', gap: '15px', alignItems: 'center' }}>
          <div className="skeleton skeleton-text" style={{ width: '60px', height: '24px' }}></div>
          <div className="skeleton" style={{ width: '80px', height: '32px', borderRadius: '4px' }}></div>
        </div>
      </div>
    ))}
  </div>
)

export const AnalyticsSkeleton = () => (
  <div className="skeleton-container">
    <div className="skeleton-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '30px' }}>
      <div className="skeleton skeleton-title" style={{ width: '250px' }}></div>
      <div style={{ display: 'flex', gap: '10px' }}>
        <div className="skeleton" style={{ width: '100px', height: '36px', borderRadius: '4px' }}></div>
        <div className="skeleton" style={{ width: '100px', height: '36px', borderRadius: '4px' }}></div>
      </div>
    </div>

    <div className="skeleton-card" style={{ height: '300px', marginBottom: '30px' }}>
      <div className="skeleton skeleton-title" style={{ width: '200px', marginBottom: '40px' }}></div>
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '150px' }}>
        <div className="skeleton" style={{ width: '150px', height: '150px', borderRadius: '50%' }}></div>
      </div>
    </div>

    <div className="skeleton-stats-grid" style={{ marginBottom: '30px' }}>
      {[1, 2, 3].map((i) => (
        <div key={i} className="skeleton-card" style={{ height: '120px' }}>
          <div className="skeleton skeleton-text" style={{ width: '60px' }}></div>
          <div className="skeleton skeleton-title" style={{ width: '100px', height: '32px', margin: '10px 0' }}></div>
        </div>
      ))}
    </div>

    <div className="skeleton-card" style={{ height: '400px' }}>
      <div className="skeleton skeleton-title" style={{ width: '180px', marginBottom: '20px' }}></div>
      <div className="skeleton" style={{ width: '100%', height: '300px', borderRadius: '4px' }}></div>
    </div>
  </div>
)

// Full page loading
export const PageLoader = () => (

  <div className="page-loader">
    <LoadingSpinner size="large" />
    <div className="page-loader-dots">
      <span></span>
      <span></span>
      <span></span>
    </div>
    <p className="page-loader-text">
      Loading your finances...
    </p>
  </div>
)

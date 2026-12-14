import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  AlertTriangle,
  Coffee,
  Cpu,
  Dumbbell,
  Eye,
  Home,
  Package,
  Plus,
  RefreshCw,
  Search,
  Shirt,
  Sparkles,
  X,
} from 'lucide-react';
import { getInventory, getProducts } from '../services/api';
import PageHeader from '../components/common/PageHeader';
import DemoBanner from '../components/common/DemoBanner';
import MetricCard from '../components/common/MetricCard';
import StatusBadge from '../components/common/StatusBadge';
import DataTable from '../components/common/DataTable';
import Loader from '../components/common/Loader';
import ErrorMessage from '../components/common/ErrorMessage';
import { useToast } from '../components/common/ToastNotification';
import { formatCurrencyPrecise, formatNumber } from '../utils/formatters';

const CATEGORY_ICON_MAP = {
  Electronics: Cpu,
  Apparel: Shirt,
  'Home & Living': Home,
  Beauty: Sparkles,
  Sports: Dumbbell,
  Pantry: Coffee,
};

const INITIAL_DEMO_FORM = {
  name: '',
  sku: '',
  category: 'Electronics',
  selling_price: '',
  cost_price: '',
  available_stock: '',
};

export default function Products() {
  const { globalSearch = '' } = useOutletContext() || {};
  const { addToast } = useToast();

  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [demoState, setDemoState] = useState({ isDemo: false, reason: null });

  const [searchQuery, setSearchQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');

  const [selectedProduct, setSelectedProduct] = useState(null);
  const [showAddDemoModal, setShowAddDemoModal] = useState(false);
  const [demoForm, setDemoForm] = useState(INITIAL_DEMO_FORM);

  const loadProductsAndInventory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [prodRes, invRes] = await Promise.all([getProducts(), getInventory()]);
      const rawProducts = Array.isArray(prodRes.data)
        ? prodRes.data
        : prodRes.data?.products || [];
      const rawInventory = Array.isArray(invRes.data)
        ? invRes.data
        : invRes.data?.inventory || [];

      const invMap = new Map();
      rawInventory.forEach((item) => {
        const key = item.product_id || item.id || item.sku;
        if (key) invMap.set(key, item);
      });

      const merged = rawProducts.map((product) => {
        const inv = invMap.get(product.id) || invMap.get(product.sku) || {};
        const stock =
          inv.available_stock ?? product.available_stock ?? product.stock ?? 0;
        const reorder = inv.reorder_point ?? product.reorder_point ?? 25;
        const derivedStatus =
          inv.stock_status ||
          product.stock_status ||
          (stock <= 0 ? 'Out of Stock' : stock <= reorder ? 'Low Stock' : 'In Stock');

        return {
          ...product,
          available_stock: stock,
          reorder_point: reorder,
          stock_status: derivedStatus,
        };
      });

      setProducts(merged);
      setDemoState({
        isDemo: prodRes.isDemo || invRes.isDemo,
        reason: prodRes.errorReason || invRes.errorReason,
      });
    } catch (err) {
      setError(err.message || 'Failed to load product inventory.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProductsAndInventory();
  }, [loadProductsAndInventory]);

  const categories = useMemo(() => {
    const unique = Array.from(new Set(products.map((p) => p.category).filter(Boolean)));
    return ['All', ...unique];
  }, [products]);

  const effectiveSearch = (searchQuery || globalSearch).trim().toLowerCase();

  const filteredProducts = useMemo(() => {
    return products.filter((item) => {
      const matchesSearch =
        !effectiveSearch ||
        item.name?.toLowerCase().includes(effectiveSearch) ||
        item.sku?.toLowerCase().includes(effectiveSearch) ||
        item.category?.toLowerCase().includes(effectiveSearch);

      const matchesCategory =
        categoryFilter === 'All' || item.category === categoryFilter;
      const matchesStatus =
        statusFilter === 'All' || item.stock_status === statusFilter;

      return matchesSearch && matchesCategory && matchesStatus;
    });
  }, [products, effectiveSearch, categoryFilter, statusFilter]);

  const summaryCounts = useMemo(() => {
    const total = products.length;
    const lowStock = products.filter((p) => p.stock_status === 'Low Stock').length;
    const outOfStock = products.filter((p) => p.stock_status === 'Out of Stock').length;
    const inStock = products.filter((p) => p.stock_status === 'In Stock').length;
    const excessStock = products.filter((p) => p.stock_status === 'Excess Stock').length;
    return { total, lowStock, outOfStock, inStock, excessStock };
  }, [products]);

  const handleAddDemoProduct = (e) => {
    e.preventDefault();
    const stock = Number(demoForm.available_stock) || 0;
    const status =
      stock <= 0 ? 'Out of Stock' : stock <= 30 ? 'Low Stock' : 'In Stock';

    const newEntry = {
      id: `demo-${Date.now()}`,
      name: demoForm.name.trim(),
      sku: demoForm.sku.trim().toUpperCase(),
      category: demoForm.category,
      selling_price: Number(demoForm.selling_price) || 0,
      cost_price: Number(demoForm.cost_price) || 0,
      available_stock: stock,
      reorder_point: 30,
      stock_status: status,
      monthly_velocity: 0,
      supplier: 'Local Demo Entry',
    };

    setProducts((prev) => [newEntry, ...prev]);
    setDemoForm(INITIAL_DEMO_FORM);
    setShowAddDemoModal(false);
    addToast({
      type: 'info',
      title: 'Added to Frontend Preview',
      message:
        'Backend product write API is not available; item added to local session preview only.',
    });
  };

  const columns = useMemo(
    () => [
      {
        key: 'name',
        label: 'Product',
        sortable: true,
        render: (row) => {
          const IconComponent = CATEGORY_ICON_MAP[row.category] || Package;
          return (
            <div className="product-cell">
              <div className="product-thumb" aria-hidden="true">
                <IconComponent size={17} />
              </div>
              <div>
                <div className="product-name">{row.name}</div>
                <div className="product-sku">{row.sku}</div>
              </div>
            </div>
          );
        },
      },
      {
        key: 'sku',
        label: 'SKU',
        sortable: true,
        render: (row) => <span className="product-sku">{row.sku}</span>,
      },
      {
        key: 'category',
        label: 'Category',
        sortable: true,
      },
      {
        key: 'selling_price',
        label: 'Selling Price',
        sortable: true,
        render: (row) => (
          <span className="tabular-nums">
            {formatCurrencyPrecise(row.selling_price)}
          </span>
        ),
      },
      {
        key: 'cost_price',
        label: 'Cost Price',
        sortable: true,
        render: (row) => (
          <span className="tabular-nums" style={{ color: 'var(--text-secondary)' }}>
            {formatCurrencyPrecise(row.cost_price)}
          </span>
        ),
      },
      {
        key: 'available_stock',
        label: 'Available Stock',
        sortable: true,
        render: (row) => (
          <span className="tabular-nums" style={{ fontWeight: 600 }}>
            {formatNumber(row.available_stock)} units
          </span>
        ),
      },
      {
        key: 'stock_status',
        label: 'Stock Status',
        sortable: true,
        render: (row) => <StatusBadge status={row.stock_status} />,
      },
      {
        key: 'actions',
        label: 'Actions',
        render: (row) => (
          <div className="action-btn-group">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setSelectedProduct(row)}
            >
              <Eye size={13} />
              Details
            </button>
          </div>
        ),
      },
    ],
    []
  );

  if (loading) {
    return <Loader message="Loading Product Inventory..." />;
  }

  if (error) {
    return (
      <ErrorMessage
        title="Product Inventory Unavailable"
        message={error}
        onRetry={loadProductsAndInventory}
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Product Inventory"
        subtitle="Monitor SKU stock levels, unit margins, and replenishment thresholds across categories."
        actions={
          <>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={loadProductsAndInventory}
            >
              <RefreshCw size={14} />
              Refresh
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setShowAddDemoModal(true)}
              title="Frontend demonstration form — backend POST /api/products is not implemented"
            >
              <Plus size={15} />
              Add Product (Demo)
            </button>
          </>
        }
      />

      <DemoBanner
        isDemo={demoState.isDemo}
        reason={demoState.reason}
        onRetry={loadProductsAndInventory}
      />

      <section className="kpi-grid-5" aria-label="Inventory Summary">
        <MetricCard
          label="Total Products"
          value={formatNumber(summaryCounts.total)}
          description="Active SKUs in catalog"
          icon={Package}
          tone="indigo"
        />
        <MetricCard
          label="Healthy Stock"
          value={formatNumber(summaryCounts.inStock)}
          description="Healthy warehouse coverage"
          icon={Package}
          tone="green"
        />
        <MetricCard
          label="Excess Stock"
          value={formatNumber(summaryCounts.excessStock)}
          description="Potential clearance candidates"
          icon={Package}
          tone="blue"
        />
        <MetricCard
          label="Low Stock Alerts"
          value={formatNumber(summaryCounts.lowStock)}
          description="Below reorder threshold"
          icon={AlertTriangle}
          tone="amber"
        />
        <MetricCard
          label="Out of Stock"
          value={formatNumber(summaryCounts.outOfStock)}
          description="Paused from promotion matching"
          icon={AlertTriangle}
          tone="red"
        />
      </section>

      <div className="surface-card">
        <div className="toolbar">
          <div className="toolbar-filters">
            <div className="input-search-wrap">
              <Search size={15} className="input-search-icon" />
              <input
                type="search"
                className="form-input with-icon"
                placeholder="Search by product name or SKU..."
                aria-label="Search products"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>

            <select
              className="form-select"
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
            >
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat === 'All' ? 'All Categories' : cat}
                </option>
              ))}
            </select>

            <select
              className="form-select"
              aria-label="Filter by stock status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="All">All Stock Statuses</option>
              <option value="In Stock">In Stock</option>
              <option value="Low Stock">Low Stock</option>
              <option value="Excess Stock">Excess Stock</option>
              <option value="Out of Stock">Out of Stock</option>
            </select>
          </div>

          <span style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
            Showing <strong>{filteredProducts.length}</strong> of{' '}
            <strong>{products.length}</strong> products
          </span>
        </div>

        <DataTable
          columns={columns}
          data={filteredProducts}
          rowKey="id"
          pageSize={8}
          initialSortKey="available_stock"
          initialSortDir="asc"
          emptyTitle="No products match your filters"
          emptyMessage="Adjust your search term, category, or stock status filter."
          emptyAction={
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                setSearchQuery('');
                setCategoryFilter('All');
                setStatusFilter('All');
              }}
            >
              Clear Filters
            </button>
          }
        />
      </div>

      {/* Product Details Modal */}
      {selectedProduct && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="product-detail-title"
          onClick={() => setSelectedProduct(null)}
        >
          <div className="modal-card wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <h2 id="product-detail-title" className="modal-title">
                  {selectedProduct.name}
                </h2>
                <span className="product-sku">SKU: {selectedProduct.sku}</span>
              </div>
              <button
                type="button"
                className="modal-close-btn"
                onClick={() => setSelectedProduct(null)}
                aria-label="Close product details"
              >
                <X size={18} />
              </button>
            </div>
            <div className="modal-body">
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <StatusBadge status={selectedProduct.stock_status} />
                <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                  Category: <strong>{selectedProduct.category}</strong>
                </span>
              </div>

              <div className="detail-grid">
                <div className="detail-item">
                  <div className="detail-label">Selling Price</div>
                  <div className="detail-value">
                    {formatCurrencyPrecise(selectedProduct.selling_price)}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Cost Price</div>
                  <div className="detail-value">
                    {formatCurrencyPrecise(selectedProduct.cost_price)}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Unit Margin</div>
                  <div className="detail-value">
                    {selectedProduct.selling_price > 0
                      ? `${(
                          ((selectedProduct.selling_price - selectedProduct.cost_price) /
                            selectedProduct.selling_price) *
                          100
                        ).toFixed(1)}%`
                      : '—'}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Available Stock</div>
                  <div className="detail-value">
                    {formatNumber(selectedProduct.available_stock)} units
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Reorder Point</div>
                  <div className="detail-value">
                    {formatNumber(selectedProduct.reorder_point)} units
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Monthly Velocity</div>
                  <div className="detail-value">
                    {selectedProduct.monthly_velocity
                      ? `${formatNumber(selectedProduct.monthly_velocity)} units/mo`
                      : '—'}
                  </div>
                </div>
              </div>

              <div className="form-note">
                Inventory edit and delete actions are disabled because the backend API
                currently exposes read-only product and inventory endpoints.
              </div>
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                disabled
                title="Not supported by backend API"
              >
                Edit (Unavailable)
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => setSelectedProduct(null)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Add Product Frontend Demonstration Modal */}
      {showAddDemoModal && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="add-product-modal-title"
          onClick={() => setShowAddDemoModal(false)}
        >
          <div className="modal-card wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2 id="add-product-modal-title" className="modal-title">
                Add Product — Frontend Demonstration
              </h2>
              <button
                type="button"
                className="modal-close-btn"
                onClick={() => setShowAddDemoModal(false)}
                aria-label="Close modal"
              >
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleAddDemoProduct}>
              <div className="modal-body">
                <div className="form-note">
                  <strong>Frontend Demonstration Mode:</strong> No backend{' '}
                  <code>POST /api/products</code> endpoint is configured. Submitting
                  adds the SKU to local browser state only.
                </div>
                <div className="form-grid">
                  <div className="form-field full">
                    <label className="form-label" htmlFor="demo-prod-name">
                      Product Name
                    </label>
                    <input
                      id="demo-prod-name"
                      type="text"
                      required
                      className="form-input"
                      placeholder="e.g., PulseFit Wireless Earbuds"
                      value={demoForm.name}
                      onChange={(e) =>
                        setDemoForm((prev) => ({ ...prev, name: e.target.value }))
                      }
                    />
                  </div>
                  <div className="form-field">
                    <label className="form-label" htmlFor="demo-prod-sku">
                      SKU
                    </label>
                    <input
                      id="demo-prod-sku"
                      type="text"
                      required
                      className="form-input"
                      placeholder="e.g., EL-1290"
                      value={demoForm.sku}
                      onChange={(e) =>
                        setDemoForm((prev) => ({ ...prev, sku: e.target.value }))
                      }
                    />
                  </div>
                  <div className="form-field">
                    <label className="form-label" htmlFor="demo-prod-cat">
                      Category
                    </label>
                    <select
                      id="demo-prod-cat"
                      className="form-select"
                      value={demoForm.category}
                      onChange={(e) =>
                        setDemoForm((prev) => ({ ...prev, category: e.target.value }))
                      }
                    >
                      {Object.keys(CATEGORY_ICON_MAP).map((cat) => (
                        <option key={cat} value={cat}>
                          {cat}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="form-field">
                    <label className="form-label" htmlFor="demo-prod-sell">
                      Selling Price ($)
                    </label>
                    <input
                      id="demo-prod-sell"
                      type="number"
                      step="0.01"
                      min="0.01"
                      required
                      className="form-input"
                      value={demoForm.selling_price}
                      onChange={(e) =>
                        setDemoForm((prev) => ({
                          ...prev,
                          selling_price: e.target.value,
                        }))
                      }
                    />
                  </div>
                  <div className="form-field">
                    <label className="form-label" htmlFor="demo-prod-cost">
                      Cost Price ($)
                    </label>
                    <input
                      id="demo-prod-cost"
                      type="number"
                      step="0.01"
                      min="0"
                      required
                      className="form-input"
                      value={demoForm.cost_price}
                      onChange={(e) =>
                        setDemoForm((prev) => ({
                          ...prev,
                          cost_price: e.target.value,
                        }))
                      }
                    />
                  </div>
                  <div className="form-field full">
                    <label className="form-label" htmlFor="demo-prod-stock">
                      Available Stock (Units)
                    </label>
                    <input
                      id="demo-prod-stock"
                      type="number"
                      min="0"
                      required
                      className="form-input"
                      value={demoForm.available_stock}
                      onChange={(e) =>
                        setDemoForm((prev) => ({
                          ...prev,
                          available_stock: e.target.value,
                        }))
                      }
                    />
                  </div>
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setShowAddDemoModal(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Add to Local Preview
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

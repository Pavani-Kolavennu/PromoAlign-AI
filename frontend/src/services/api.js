import axios from 'axios';
import {
  FALLBACK_CAMPAIGNS,
  FALLBACK_CUSTOMERS,
  FALLBACK_DASHBOARD_SUMMARY,
  FALLBACK_INVENTORY,
  FALLBACK_PRODUCTS,
  FALLBACK_RECOMMENDATIONS,
} from './fallbackData';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 8000,
  headers: {
    'Content-Type': 'application/json',
  },
});

function normalizeApiError(error) {
  if (error.response) {
    const serverMessage =
      error.response.data?.detail ||
      error.response.data?.message ||
      `HTTP ${error.response.status}`;
    return {
      message: serverMessage,
      status: error.response.status,
      isNetworkError: false,
    };
  }

  if (error.code === 'ECONNABORTED') {
    return {
      message: 'Request timed out',
      status: null,
      isNetworkError: true,
    };
  }

  return {
    message: error.message || 'Network connection refused',
    status: null,
    isNetworkError: true,
  };
}

apiClient.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(normalizeApiError(error))
);

/**
 * Executes an API request and falls back to development data ONLY when the
 * backend service is unreachable (network error / timeout / 5xx).
 * Never silently hides 4xx client errors or mutates live responses.
 */
async function executeWithFallback(requestFn, fallbackPayload) {
  try {
    const response = await requestFn();
    return {
      data: response.data,
      isDemo: false,
      errorReason: null,
    };
  } catch (err) {
    if (err.isNetworkError || (err.status && err.status >= 500)) {
      return {
        data: fallbackPayload,
        isDemo: true,
        errorReason: err.message,
      };
    }
    throw err;
  }
}

export async function getDashboardSummary() {
  return executeWithFallback(
    () => apiClient.get('/api/dashboard/summary'),
    FALLBACK_DASHBOARD_SUMMARY
  );
}

export async function getProducts(params = {}) {
  const result = await executeWithFallback(
    () => apiClient.get('/api/products', { params }),
    FALLBACK_PRODUCTS
  );
  if (result.isDemo || !Array.isArray(result.data)) return result;
  return {
    ...result,
    data: result.data.map((product) => ({
      ...product,
      id: product.product_id,
      sku: product.product_id,
      name: product.product_name,
    })),
  };
}

export async function getInventory(params = {}) {
  const result = await executeWithFallback(
    () => apiClient.get('/api/inventory', { params }),
    FALLBACK_INVENTORY
  );
  if (result.isDemo || !Array.isArray(result.data)) return result;
  return {
    ...result,
    data: result.data.map((item) => ({
      ...item,
      available_stock: item.current_stock ?? 0,
      reorder_point: item.reorder_point ?? 0,
    })),
  };
}

export async function getCustomers(params = {}) {
  return executeWithFallback(
    () => apiClient.get('/api/customers', { params }),
    FALLBACK_CUSTOMERS
  );
}

export async function getRecommendations(params = {}) {
  return executeWithFallback(
    () => apiClient.get('/api/recommendations', { params }),
    FALLBACK_RECOMMENDATIONS
  );
}

export async function getCampaigns(params = {}) {
  return executeWithFallback(
    () => apiClient.get('/api/campaigns', { params }),
    FALLBACK_CAMPAIGNS
  );
}

export async function getProductRecommendations(customerId, params = {}) {
  const response = await apiClient.get('/api/recommendations/products', {
    params: { customer_id: customerId, ...params },
  });
  return response.data;
}

export async function getSalesModelMetrics() {
  const response = await apiClient.get('/api/recommendations/model');
  return response.data;
}

export async function getPurchaseProbability(params) {
  const response = await apiClient.get('/api/recommendations/purchase-probability', {
    params,
  });
  return response.data;
}

export async function approveRecommendation(recommendationId) {
  const response = await apiClient.post(
    `/api/recommendations/${recommendationId}/approve`
  );
  return response.data;
}

export async function rejectRecommendation(recommendationId) {
  const response = await apiClient.post(
    `/api/recommendations/${recommendationId}/reject`
  );
  return response.data;
}

export async function approveCampaign(campaignId) {
  const response = await apiClient.post(`/api/campaigns/${campaignId}/approve`);
  return response.data;
}

export async function rejectCampaign(campaignId) {
  const response = await apiClient.post(`/api/campaigns/${campaignId}/reject`);
  return response.data;
}

export default apiClient;

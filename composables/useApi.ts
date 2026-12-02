export interface MarketCard {
  id: number
  slug: string
  question: string
  category: string
  icon: string
  color: string
  status: 'active' | 'resolved'
  resolution?: 'yes' | 'no' | 'void' | null
  featured: boolean
  yes_price: number
  no_price: number
  change_24h: number
  volume: number
  liquidity: number
  end_date: string
  created_at: string
  sparkline: [number, number][]
}

export interface Trade {
  id: number
  market_slug: string
  market_question: string
  outcome: 'yes' | 'no'
  side: 'buy' | 'sell'
  price: number
  shares: number
  notional: number
  source: string
  taker: string
  created_at: string
}

export interface MyUser {
  id: number
  username: string
  wallet_address: string
  is_admin: boolean
  usdc_balance: number
}

export function useApi() {
  const token = useState<string | null>('auth-token')

  async function api<T>(path: string, opts: any = {}): Promise<T> {
    const headers: Record<string, string> = { ...(opts.headers || {}) }
    if (token.value) headers.Authorization = `Bearer ${token.value}`
    return await $fetch<T>(`/api${path}`, {
      ...opts,
      headers,
      baseURL: '',
      responseType: 'json',
      retry: 0,
    })
  }

  return { api }
}

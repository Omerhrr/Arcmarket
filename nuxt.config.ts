export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: false,
  modules: ['@nuxtjs/tailwindcss'],
  app: {
    head: {
      title: 'arcmarket — Prediction Markets on Arc',
      htmlAttrs: { lang: 'en' },
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'description', content: 'Trade on the outcome of real-world events. Prediction markets on the Arc blockchain.' },
      ],
      link: [
        { rel: 'preconnect', href: 'https://fonts.googleapis.com' },
        { rel: 'preconnect', href: 'https://fonts.gstatic.com', crossorigin: '' },
        { rel: 'stylesheet', href: 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap' },
      ],
    },
  },
  css: ['~/assets/css/main.css'],
  runtimeConfig: {
    apiTarget: 'http://127.0.0.1:8000',
  },
  nitro: {
    routeRules: {
      '/api/**': { cors: true },
    },
  },
})

/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Where the API runs. Default: http://localhost:8000 */
  readonly VITE_API_URL?: string
  /** MapLibre style URL. Default: OpenFreeMap Positron (free, no API key). */
  readonly VITE_MAP_STYLE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}

/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "1" — статическое демо без бэкенда (GitHub Pages). */
  readonly VITE_STATIC_DEMO?: string;
  /** Шаблон URL тайлов подложки. */
  readonly VITE_TILES_URL?: string;
  /** Базовый путь сборки (для GitHub Pages). */
  readonly VITE_BASE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

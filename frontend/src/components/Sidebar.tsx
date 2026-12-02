import { useEffect, useState } from 'react';

import { getProfiles } from '../api/client';

type BackendStatus = 'checking' | 'ok' | 'offline';

interface WizardStep {
  id: number;
  title: string;
  description: string;
  placeholder: boolean;
}

const WIZARD_STEPS: WizardStep[] = [
  {
    id: 1,
    title: 'Проект и данные',
    description:
      'Карта города загружается справа; позже здесь появится загрузка файла карты и выбор сохранённого проекта.',
    placeholder: false,
  },
  {
    id: 2,
    title: 'Участки',
    description: 'Заглушка: выбор полей и дорог, приоритеты и глубина снега.',
    placeholder: true,
  },
  {
    id: 3,
    title: 'Точки',
    description: 'Заглушка: базы, финиши и пункты вывоза снега.',
    placeholder: true,
  },
  {
    id: 4,
    title: 'Парк машин',
    description: 'Заглушка: типы машин, количество, вместимость и стоимость.',
    placeholder: true,
  },
  {
    id: 5,
    title: 'Настройки',
    description: 'Заглушка: режим A/B, цель, лимит времени расчёта и seed.',
    placeholder: true,
  },
  {
    id: 6,
    title: 'Расчёт',
    description: 'Заглушка: запуск расчёта, прогресс и экран результата.',
    placeholder: true,
  },
];

const STATUS_LABEL: Record<BackendStatus, string> = {
  checking: 'backend: проверка…',
  ok: 'backend: ок',
  offline: 'backend: нет связи',
};

const STATUS_COLOR: Record<BackendStatus, string> = {
  checking: 'text-slate-500',
  ok: 'text-emerald-600',
  offline: 'text-red-600',
};

const STATUS_DOT: Record<BackendStatus, string> = {
  checking: 'bg-slate-400',
  ok: 'bg-emerald-500',
  offline: 'bg-red-500',
};

export function Sidebar() {
  const [activeStep, setActiveStep] = useState(1);
  const [status, setStatus] = useState<BackendStatus>('checking');
  const [profileCount, setProfileCount] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;

    const checkBackend = () => {
      getProfiles()
        .then((profiles) => {
          if (cancelled) {
            return;
          }
          setProfileCount(profiles.length);
          setStatus('ok');
        })
        .catch(() => {
          if (cancelled) {
            return;
          }
          setProfileCount(null);
          setStatus('offline');
        });
    };

    checkBackend();
    const timer = window.setInterval(checkBackend, 15000);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  const step = WIZARD_STEPS.find((item) => item.id === activeStep) ?? WIZARD_STEPS[0];

  return (
    <aside className="flex w-96 shrink-0 flex-col border-r border-slate-200 bg-panel">
      <header className="border-b border-slate-200 px-4 py-3">
        <h1 className="text-lg font-semibold text-slate-900">
          Планировщик маршрутов
        </h1>
        <p className="text-sm text-slate-500">Мастер сценария, шаги 1–6</p>
      </header>

      <nav className="flex flex-wrap gap-1 border-b border-slate-200 px-3 py-2">
        {WIZARD_STEPS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setActiveStep(item.id)}
            className={
              item.id === activeStep
                ? 'rounded bg-blue-600 px-2.5 py-1 text-sm font-medium text-white'
                : 'rounded px-2.5 py-1 text-sm text-slate-600 hover:bg-slate-200'
            }
          >
            {item.id}
          </button>
        ))}
      </nav>

      <div className="flex-1 overflow-y-auto px-4 py-4">
        <h2 className="text-base font-semibold text-slate-900">
          Шаг {step.id}. {step.title}
        </h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">{step.description}</p>

        {step.placeholder ? (
          <p className="mt-4 rounded border border-dashed border-slate-300 bg-white px-3 py-2 text-sm text-slate-500">
            Раздел пока не реализован — это часть каркаса.
          </p>
        ) : (
          <ul className="mt-4 space-y-1 text-sm text-slate-600">
            <li>• Карта: {status === 'offline' ? 'недоступна' : 'загружается справа'}</li>
            <li>
              • Профили:{' '}
              {profileCount === null ? 'нет данных' : `${profileCount} от backend`}
            </li>
          </ul>
        )}
      </div>

      <footer className="border-t border-slate-200 px-4 py-3 text-sm">
        <span className="flex items-center gap-2">
          <span className={`h-2.5 w-2.5 rounded-full ${STATUS_DOT[status]}`} />
          <span className={STATUS_COLOR[status]}>{STATUS_LABEL[status]}</span>
        </span>
        {status === 'ok' && profileCount !== null && (
          <p className="mt-1 text-xs text-slate-500">
            Профилей от backend: {profileCount}
          </p>
        )}
      </footer>
    </aside>
  );
}

export default Sidebar;

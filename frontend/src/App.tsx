import { MapView } from './map/MapView';
import { Sidebar } from './components/Sidebar';

export function App() {
  return (
    <div className="flex h-screen w-screen overflow-hidden bg-slate-100 text-slate-900">
      <Sidebar />
      <main className="relative min-w-0 flex-1">
        <MapView />
      </main>
    </div>
  );
}

export default App;

import { BrowserRouter } from 'react-router-dom';
import { AppRoutes } from '@/routes/AppRoutes';
import { TooltipProvider } from '@/shared/components/ui';

export function App() {
  return (
    <TooltipProvider delayDuration={200}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </TooltipProvider>
  );
}

import { RouterProvider } from 'react-router-dom';
import { AuthProvider } from '@/app/AuthContext';
import { BackendStatusProvider } from '@/app/BackendStatusContext';
import { router } from '@/app/router';

export function App() {
  return (
    <BackendStatusProvider>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </BackendStatusProvider>
  );
}

export default App;

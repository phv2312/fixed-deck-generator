import CssBaseline from "@mui/material/CssBaseline";
import { ThemeProvider } from "@mui/material/styles";
import { MutationCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { refreshUsage } from "@/features/usage";
import { ApiError } from "@/shared/api";
import { theme } from "@/shared/theme/theme";

const MAX_RETRIES = 2;

const queryClient: QueryClient = new QueryClient({
  // An AI edit and an upload use tokens. The AI edit shares its mutation with every deck edit, so each
  // settled mutation reads the usage again. It is one small request.
  mutationCache: new MutationCache({ onSettled: () => void refreshUsage(queryClient) }),
  defaultOptions: {
    queries: {
      retry: (count, error) => !(error instanceof ApiError && error.status >= 400 && error.status < 500) && count < MAX_RETRIES,
      refetchOnWindowFocus: false,
    },
  },
});

export function Providers({ children }: { children: ReactNode }): React.JSX.Element {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        {children}
      </ThemeProvider>
    </QueryClientProvider>
  );
}

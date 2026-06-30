import { createContext, useContext, useEffect } from 'react';

/* Dark — the "black & electric green" agri-tech identity — is now the ONLY theme the app ships;
   there is no light mode to fall back to or toggle into. (A previous revision defaulted to dark
   but still allowed a saved 'light' preference from localStorage to override it, which is exactly
   why a returning browser could keep showing the old light theme after the redesign shipped.)
   useTheme() is kept as a context (rather than deleting it outright) only because it's still a
   convenient single place components reach for theme-aware values; theme itself is now constant. */
const ThemeContext = createContext({ theme: 'dark' });

export function ThemeProvider({ children }) {
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', 'dark');
    localStorage.removeItem('agriland_theme');
  }, []);

  return (
    <ThemeContext.Provider value={{ theme: 'dark' }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  return useContext(ThemeContext);
}

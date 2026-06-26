import { createContext, useContext, useRef } from 'react';
import { Session } from '../api/api.js';

/* Wraps the module-level `Session` object (sessionStorage-backed) from api.js so components can
   read/mutate it without reaching for a global. `Session` itself stays a plain mutable object
   (exactly like the vanilla version) — this context just hands out a stable reference to it,
   since most consumers (api.js calls, Diagnosis, AI) already expect to read/write its fields
   directly rather than go through React state/setters. */
const SessionContext = createContext(Session);

export function SessionProvider({ children }) {
  // Load any previously-saved session once, synchronously, before first render.
  const loaded = useRef(false);
  if (!loaded.current) {
    Session.load();
    loaded.current = true;
  }
  return (
    <SessionContext.Provider value={Session}>
      {children}
    </SessionContext.Provider>
  );
}

export function useSession() {
  return useContext(SessionContext);
}

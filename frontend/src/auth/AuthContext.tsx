import React, { createContext, useContext, useEffect, useState } from 'react';
import { api, getToken, setToken } from '../api/client';
import type { Utilizador } from '../types/api';

interface AuthContextValue {
  utilizador: Utilizador | null;
  carregando: boolean;
  entrar: (email: string, password: string) => Promise<Utilizador>;
  sair: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [utilizador, setUtilizador] = useState<Utilizador | null>(null);
  const [carregando, setCarregando] = useState<boolean>(true);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setCarregando(false);
      return;
    }
    api
      .me()
      .then((u) => setUtilizador(u))
      .catch(() => {
        setToken(null);
        setUtilizador(null);
      })
      .finally(() => setCarregando(false));
  }, []);

  const entrar = async (email: string, password: string): Promise<Utilizador> => {
    const res = await api.login(email, password);
    setToken(res.access_token);
    setUtilizador(res.utilizador);
    return res.utilizador;
  };

  const sair = async (): Promise<void> => {
    try {
      await api.logout();
    } catch {
      // ignora se sessão já expirou
    }
    setToken(null);
    setUtilizador(null);
  };

  return (
    <AuthContext.Provider value={{ utilizador, carregando, entrar, sair }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth deve ser utilizado dentro de AuthProvider.');
  }
  return ctx;
}

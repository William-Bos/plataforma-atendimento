import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { tokenSalvo } from "./api";

interface Evento {
  tipo: "mensagem" | "conversa" | "equipe";
  conversaId?: number;
  telefone?: string;
}

/** Mantém o painel em dia: cada aviso do servidor atualiza as consultas afetadas. */
export function useTempoReal(ativo: boolean) {
  const cliente = useQueryClient();
  useEffect(() => {
    if (!ativo) return;
    let ws: WebSocket | null = null;
    let fechado = false;
    let espera = 1000;

    const conectar = () => {
      const protocolo = window.location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${protocolo}://${window.location.host}/api/ws?token=${tokenSalvo() ?? ""}`);
      ws.onopen = () => (espera = 1000);
      ws.onmessage = (e) => {
        const evento = JSON.parse(e.data) as Evento;
        if (evento.tipo === "equipe") {
          cliente.invalidateQueries({ queryKey: ["usuarios"] });
          cliente.invalidateQueries({ queryKey: ["filas"] });
          return;
        }
        cliente.invalidateQueries({ queryKey: ["conversas"] });
        cliente.invalidateQueries({ queryKey: ["filas"] });
        if (evento.conversaId) {
          cliente.invalidateQueries({ queryKey: ["conversa", evento.conversaId] });
          cliente.invalidateQueries({ queryKey: ["mensagens", evento.conversaId] });
        }
        if (evento.telefone) cliente.invalidateQueries({ queryKey: ["celular", evento.telefone] });
      };
      ws.onclose = () => {
        if (fechado) return;
        setTimeout(conectar, espera);
        espera = Math.min(espera * 2, 15000);
      };
    };
    conectar();
    return () => {
      fechado = true;
      ws?.close();
    };
  }, [ativo, cliente]);
}

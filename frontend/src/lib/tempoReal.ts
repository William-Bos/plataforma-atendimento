import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { tokenSalvo } from "./api";

interface Evento {
  tipo: "conectado" | "mensagem" | "conversa" | "equipe";
}

/** Mantém o painel em dia: cada aviso do servidor atualiza as consultas afetadas. */
export function useTempoReal(ativo: boolean) {
  const cliente = useQueryClient();
  useEffect(() => {
    if (!ativo) return;
    let ws: WebSocket | null = null;
    let fechado = false;
    let espera = 1000;
    let reconectar: ReturnType<typeof setTimeout>;

    const conectar = () => {
      const token = tokenSalvo();
      if (fechado || !token) return;
      const protocolo = window.location.protocol === "https:" ? "wss" : "ws";
      const conexao = new WebSocket(`${protocolo}://${window.location.host}/api/ws`);
      ws = conexao;
      conexao.onopen = () => conexao.send(token);
      ws.onmessage = (e) => {
        const evento = JSON.parse(e.data) as Evento;
        if (evento.tipo === "conectado") {
          espera = 1000;
          return;
        }
        if (evento.tipo === "equipe") {
          cliente.invalidateQueries({ queryKey: ["usuarios"] });
          cliente.invalidateQueries({ queryKey: ["filas"] });
          return;
        }
        cliente.invalidateQueries({ queryKey: ["conversas"] });
        cliente.invalidateQueries({ queryKey: ["filas"] });
        cliente.invalidateQueries({ queryKey: ["conversa"] });
        cliente.invalidateQueries({ queryKey: ["mensagens"] });
        cliente.invalidateQueries({ queryKey: ["celular"] });
      };
      ws.onclose = (evento) => {
        if (fechado || evento.code === 4401) return;
        reconectar = setTimeout(conectar, espera);
        espera = Math.min(espera * 2, 15000);
      };
    };
    conectar();
    return () => {
      fechado = true;
      clearTimeout(reconectar);
      ws?.close();
    };
  }, [ativo, cliente]);
}

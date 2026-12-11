import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { iniciarObservacao, msDesdeAtividade, registrarAtividade } from "../lib/atividade";
import { useSessao } from "../lib/sessao";
import Modal from "./Modal";

/** Derruba a sessão sozinha depois do tempo sem atividade, avisando 1 minuto antes. */
export default function AvisoSessao({ minutos }: { minutos: number }) {
  const { sair } = useSessao();
  const [restante, setRestante] = useState<number | null>(null);

  useEffect(() => iniciarObservacao(), []);
  useEffect(() => {
    const limite = minutos * 60_000;
    const id = setInterval(() => {
      const falta = limite - msDesdeAtividade();
      if (falta <= 0) {
        sessionStorage.setItem("atendimento.sessaoExpirou", "1");
        void sair();
      } else setRestante(falta <= 60_000 ? Math.ceil(falta / 1000) : null);
    }, 1000);
    return () => clearInterval(id);
  }, [minutos, sair]);

  if (restante === null) return null;
  return (
    <Modal
      titulo="Você ainda está aí?"
      aoFechar={() => {
        registrarAtividade();
        void api("/eu");
      }}
    >
      <p className="text-sm text-stone-600">
        Por segurança, sua sessão termina em <strong>{restante}s</strong> sem atividade.
      </p>
      <div className="mt-5 flex gap-3">
        <button
          className="botao flex-1"
          autoFocus
          onClick={() => {
            registrarAtividade();
            void api("/eu");
          }}
        >
          Continuar conectado
        </button>
        <button className="botao-leve" onClick={() => void sair()}>
          Sair agora
        </button>
      </div>
    </Modal>
  );
}

// Marca quando a pessoa mexeu na tela pela última vez. O servidor só renova a sessão com atividade de verdade,
// então consultas automáticas em segundo plano não deixam uma tela esquecida aberta para sempre.
let ultima = Date.now();
const ouvintes = new Set<() => void>();

export function registrarAtividade() {
  ultima = Date.now();
  ouvintes.forEach((f) => f());
}
export const msDesdeAtividade = () => Date.now() - ultima;
export const houveAtividadeRecente = () => msDesdeAtividade() < 60_000;

export function iniciarObservacao(): () => void {
  const eventos = ["pointerdown", "keydown", "wheel", "touchstart"] as const;
  let travado = false;
  const aoMexer = () => {
    if (travado) return;
    travado = true;
    registrarAtividade();
    setTimeout(() => (travado = false), 1000);
  };
  eventos.forEach((e) => window.addEventListener(e, aoMexer, { passive: true }));
  return () => eventos.forEach((e) => window.removeEventListener(e, aoMexer));
}

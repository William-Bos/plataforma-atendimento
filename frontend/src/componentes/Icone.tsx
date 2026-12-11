const CAMINHOS = {
  conversas: "M4 5h16v11H8l-4 4V5Z",
  contatos: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-7 8a7 7 0 0 1 14 0",
  equipe: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm-6 9a6 6 0 0 1 12 0M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14a6 6 0 0 1 3 6",
  ajustes: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm7.4-3a7.4 7.4 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7 7 0 0 0-2-1.2L14.5 3h-5l-.4 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6a7.4 7.4 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 2 1.2l.4 2.6h5l.4-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2Z",
  celular: "M7 2h10v20H7zM11 18h2",
  sair: "M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10",
  enviar: "M4 12 20 4l-6 16-3-7-7-1Z",
  busca: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14Zm9 2-4-4",
  fechar: "M6 6l12 12M18 6 6 18",
  automacoes: "M13 2 4 14h7l-1 8 9-12h-7l1-8Z",
  agenda: "M4 5h16v15H4zM8 3v4m8-4v4M4 10h16M8 14h2m4 0h2",
  relatorios: "M4 4v16h16M8 16v-4m5 4V8m5 8V5",
  campanhas: "M4 10v4h4l11 5V5L8 10H4Zm4 4 2 6h3",
  ok: "M5 12.5l4.5 4.5L19 7.5",
  olho: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Zm10 3a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
  olhoFechado: "M3 3l18 18M10.6 6.2A9.8 9.8 0 0 1 12 6c6.5 0 10 6 10 6a17 17 0 0 1-3.2 3.7M6.4 7.5C3.7 9.2 2 12 2 12s3.5 6 10 6c1.4 0 2.7-.3 3.8-.7",
  copiar: "M9 9h11v11H9zM5 15V4h11",
  cadeado: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3",
  nota: "M5 4h14v12l-4 4H5V4Zm10 16v-4h4",
  sol: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
  lua: "M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z",
  whatsapp: "M4 20l1.3-4A8 8 0 1 1 8 18.7L4 20Zm5-11c0 3.5 2.5 6 6 6l1-1.5-2-1-1 .8A4 4 0 0 1 10.7 11l.8-1-1-2L9 9Z",
  passos: "M5 6h2m4 0h8M5 12h2m4 0h8M5 18h2m4 0h8",
  papel: "M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6l7-3Zm-3 9 2 2 4-4",
  fila: "M4 6h16M4 12h16M4 18h10",
  ia: "M12 3v3m0 12v3M3 12h3m12 0h3M7 7l2 2m6 6 2 2M7 17l2-2m6-6 2-2M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
  livro: "M5 4h9a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3V4Zm0 13a3 3 0 0 1 3-3h9",
  plugue: "M9 3v5m6-5v5M7 8h10v3a5 5 0 0 1-10 0V8Zm5 8v5",
  chave: "M14 10a4 4 0 1 0-4 4l1 1h2v2h2v2h3v-3l-4-4Z",
  raio: "M5 12h14M12 5v14",
} as const;

export type NomeIcone = keyof typeof CAMINHOS;

export default function Icone({ nome, className = "h-5 w-5" }: { nome: NomeIcone; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden>
      <path d={CAMINHOS[nome]} />
    </svg>
  );
}

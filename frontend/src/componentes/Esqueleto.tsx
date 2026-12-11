/** Esqueleto de carregamento: mostra a forma do conteúdo na hora (Doherty), em vez de "Carregando…". */
export default function Esqueleto({ linhas = 3, rotulo = "Carregando" }: { linhas?: number; rotulo?: string }) {
  return (
    <div role="status" aria-label={rotulo} className="space-y-2">
      {Array.from({ length: linhas }, (_, i) => (
        <div key={i} className="esqueleto h-4" style={{ width: `${92 - ((i * 17) % 35)}%` }} />
      ))}
    </div>
  );
}

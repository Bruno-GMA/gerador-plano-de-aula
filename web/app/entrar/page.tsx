import { Entrar } from "@/components/Entrar";
import { voltaSegura } from "@/lib/auth";

export const dynamic = "force-dynamic";

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function PaginaEntrar({ searchParams }: Props) {
  const { volta } = await searchParams;
  // Só caminho interno: qualquer outra coisa vira "/" (ver voltaSegura).
  const destino = voltaSegura(typeof volta === "string" ? volta : undefined);
  return (
    <div className="pagina">
      <header className="topo">
        <h1>Roteirize</h1>
        <p>Língua Portuguesa · 6º e 7º ano</p>
      </header>
      <main className="mesa-entrar">
        <Entrar volta={destino} />
      </main>
    </div>
  );
}

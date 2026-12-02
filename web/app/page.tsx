import { Roteirize } from "@/components/Roteirize";
import { modelos } from "@/lib/modelos";

export const dynamic = "force-dynamic";

export default function Home() {
  return <Roteirize modelos={modelos()} />;
}

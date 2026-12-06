// Način rada programa (admin ili korisnička verzija), iz GET /api/info; dijele ga svi ekrani.
import * as api from "./api";
import type { Info } from "./types";

export const sistem = $state<{ info: Info | null }>({ info: null });

export const isUser = () => sistem.info?.nacin === "korisnik";

export async function loadInfo(refresh = false): Promise<Info | null> {
  try {
    sistem.info = await api.info(refresh);
  } catch {
    // server nedostupan: ekran ostaje kakav je bio
  }
  return sistem.info;
}

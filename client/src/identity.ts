/**
 * Who is signed in, bootstrapped into the page by templates/app.html rather
 * than fetched: the server knows it from the session cookie, and it cannot
 * change while the page is open.
 */

export interface SignedInUser {
  orcid_id: string;
  name: string | null;
}

declare global {
  interface Window {
    ZAPP_SIGNED_IN_USER?: SignedInUser | null;
  }
}

export const signedInUser = (): SignedInUser | null =>
  window.ZAPP_SIGNED_IN_USER ?? null;

const ORCID_PREFIX = "ORCID:";

/** Memberships carry the CURIE form; the bootstrap carries the bare id. */
export const asCurie = (orcidId: string) => `${ORCID_PREFIX}${orcidId}`;

export const bareOrcid = (curie: string) => curie.replace(ORCID_PREFIX, "");

const ORCID_URL = /^(?:https?:\/\/)?(?:www\.)?orcid\.org\//i;

/**
 * An ORCID as typed or pasted (bare, a CURIE, or its orcid.org URL), as the
 * CURIE a membership stores. The id itself is not checked.
 */
export const typedOrcid = (text: string) => {
  const id = text.trim().replace(ORCID_URL, "").replace(/^ORCID:/i, "");
  return id && asCurie(id.toUpperCase());
};

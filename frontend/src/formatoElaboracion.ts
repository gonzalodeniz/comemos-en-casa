// Define el formato persistido de la elaboración enriquecida.
import DOMPurify from "dompurify";

// Identifica los documentos enriquecidos en el campo de texto de la API.
export const PREFIJO_ELABORACION = "elaboracion:html:v1\n";

// Limita los elementos que pueden mostrarse o cargarse en el editor.
export function limpiarElaboracion(html: string) {
  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS: ["p", "br", "h3", "h4", "strong", "em", "u", "s", "ul", "ol", "li", "a"],
    ALLOWED_ATTR: ["href", "start"],
    ALLOWED_URI_REGEXP: /^https?:\/\//i,
    ALLOW_DATA_ATTR: false,
    ALLOW_ARIA_ATTR: false,
  });
}


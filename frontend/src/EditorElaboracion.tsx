// Edita la elaboración y distingue el formato enriquecido del texto anterior.
import { useState } from "react";
import { EditorContent, useEditor, useEditorState } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import { limpiarElaboracion, PREFIJO_ELABORACION } from "./formatoElaboracion";

// Convierte el texto anterior en párrafos sin interpretar sus etiquetas como HTML.
function contenidoInicial(valor: string) {
  if (valor.startsWith(PREFIJO_ELABORACION)) return limpiarElaboracion(valor.slice(PREFIJO_ELABORACION.length));
  return {
    type: "doc",
    content: valor.split(/\r?\n/).map(linea => ({
      type: "paragraph",
      content: linea.split(/(https?:\/\/[^\s<>"']+)/gi).filter(Boolean).map(text => ({
        type: "text",
        text,
        ...(/^https?:\/\//i.test(text) ? { marks: [{ type: "link", attrs: { href: text } }] } : {}),
      })),
    })),
  };
}

// Comprueba la URL sin depender de métodos recientes del navegador.
function esUrlValida(href: string) {
  try { return Boolean(new URL(href).hostname); } catch { return false; }
}

// Configura únicamente los formatos previstos para la elaboración.
const extensiones = [StarterKit.configure({
  heading: { levels: [3, 4] },
  link: { openOnClick: false, isAllowedUri: (url, ctx) => /^https?:\/\//i.test(url) && ctx.defaultValidate(url) },
  blockquote: false,
  code: false,
  codeBlock: false,
  horizontalRule: false,
  trailingNode: false,
})];

// Presenta el campo editable y publica el HTML saneado cuando cambia el documento.
export default function EditorElaboracion({ valor, alCambiar }: { valor: string; alCambiar: (valor: string) => void }) {
  const [contenido] = useState(() => contenidoInicial(valor));
  const editor = useEditor({
    extensions: extensiones,
    content: contenido,
    editorProps: { attributes: { role: "textbox", "aria-label": "Elaboración", "aria-multiline": "true" } },
    onUpdate: ({ editor }) => alCambiar(editor.isEmpty ? "" : PREFIJO_ELABORACION + limpiarElaboracion(editor.getHTML())),
  });
  // Mantiene los controles sincronizados con la selección y el historial.
  const estado = useEditorState({
    editor,
    selector: ({ editor }) => editor && ({
      encabezado: editor.isActive("heading", { level: 4 }) ? "4" : editor.isActive("heading", { level: 3 }) ? "3" : "",
      negrita: editor.isActive("bold"),
      cursiva: editor.isActive("italic"),
      subrayado: editor.isActive("underline"),
      numerada: editor.isActive("orderedList"),
      vinetas: editor.isActive("bulletList"),
      enlace: editor.isActive("link"),
      deshacer: editor.can().undo(),
      rehacer: editor.can().redo(),
    }),
  });
  if (!editor || !estado) return null;

  // Inserta o edita un enlace HTTP(S), o lo retira si se deja vacío.
  function editarEnlace() {
    if (!editor) return;
    const entrada = window.prompt("URL del enlace (https://). Deja el campo vacío para quitarlo.", editor.getAttributes("link").href ?? "");
    if (entrada === null) return;
    const href = entrada.trim();
    const cadena = editor.chain().focus(undefined, { scrollIntoView: false }).extendMarkRange("link");
    if (!href) cadena.unsetLink().run();
    else if (!/^https?:\/\//i.test(href) || !esUrlValida(href)) window.alert("Introduce una URL HTTP o HTTPS válida.");
    else if (editor.state.selection.empty && !editor.isActive("link")) {
      cadena.insertContent({ type: "text", text: href, marks: [{ type: "link", attrs: { href } }] }).run();
    } else cadena.setLink({ href }).run();
  }

  return <div className="receta-editor">
    <div className="receta-editor-etiqueta">Elaboración</div>
    <div className="receta-editor-controles" role="group" aria-label="Formato de elaboración">
      <select aria-label="Estilo de párrafo" value={estado.encabezado} onChange={evento => {
        const nivel = evento.target.value;
        const cadena = editor.chain().focus(undefined, { scrollIntoView: false });
        if (nivel === "3" || nivel === "4") cadena.setHeading({ level: nivel === "3" ? 3 : 4 }).run();
        else cadena.setParagraph().run();
      }}>
        <option value="">Párrafo</option>
        <option value="3">Encabezado</option>
        <option value="4">Subencabezado</option>
      </select>
      <button type="button" className="secondary" title="Negrita" aria-label="Negrita" aria-pressed={estado.negrita} onClick={() => editor.chain().focus(undefined, { scrollIntoView: false }).toggleBold().run()}><b>N</b></button>
      <button type="button" className="secondary" title="Cursiva" aria-label="Cursiva" aria-pressed={estado.cursiva} onClick={() => editor.chain().focus(undefined, { scrollIntoView: false }).toggleItalic().run()}><i>C</i></button>
      <button type="button" className="secondary" title="Subrayado" aria-label="Subrayado" aria-pressed={estado.subrayado} onClick={() => editor.chain().focus(undefined, { scrollIntoView: false }).toggleUnderline().run()}><u>S</u></button>
      <button type="button" className="secondary" aria-pressed={estado.numerada} onClick={() => editor.chain().focus(undefined, { scrollIntoView: false }).toggleOrderedList().run()}>Numeración</button>
      <button type="button" className="secondary" aria-pressed={estado.vinetas} onClick={() => editor.chain().focus(undefined, { scrollIntoView: false }).toggleBulletList().run()}>Viñetas</button>
      <button type="button" className="secondary" aria-pressed={estado.enlace} onClick={editarEnlace}>Enlace</button>
      <button type="button" className="secondary" disabled={!estado.deshacer} onClick={() => editor.chain().focus(undefined, { scrollIntoView: false }).undo().run()}>Deshacer</button>
      <button type="button" className="secondary" disabled={!estado.rehacer} onClick={() => editor.chain().focus(undefined, { scrollIntoView: false }).redo().run()}>Rehacer</button>
    </div>
    <EditorContent editor={editor} />
  </div>;
}

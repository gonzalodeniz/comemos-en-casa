// @vitest-environment jsdom
// Verifica la edición enriquecida y la compatibilidad con recetas anteriores.
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import EditorElaboracion from "./EditorElaboracion";
import { limpiarElaboracion, PREFIJO_ELABORACION } from "./formatoElaboracion";

afterEach(cleanup);

// Comprueba que abrir un texto anterior no lo cambia y que el formato se publica al editarlo.
it("conserva el texto anterior y guarda los encabezados al editar", async () => {
  const alCambiar = vi.fn();
  const usuario = userEvent.setup();
  render(<EditorElaboracion valor={"Preparación\n<literal> https://example.com"} alCambiar={alCambiar} />);
  const campo = await screen.findByRole("textbox", { name: "Elaboración" });
  expect(campo.querySelector("p")?.textContent).toBe("Preparación");
  expect(campo.textContent).toContain("<literal>");
  expect(campo.querySelector("a")?.getAttribute("href")).toBe("https://example.com");
  expect(alCambiar).not.toHaveBeenCalled();
  await usuario.selectOptions(screen.getByRole("combobox", { name: "Estilo de párrafo" }), "3");
  await waitFor(() => expect(alCambiar).toHaveBeenLastCalledWith(
    PREFIJO_ELABORACION + '<h3>Preparación</h3><p>&lt;literal&gt; <a href="https://example.com">https://example.com</a></p>',
  ));
});

// Comprueba que el editor restaura el formato guardado y descarta elementos y atributos ajenos a la receta.
it("recupera la elaboración enriquecida con los formatos permitidos", async () => {
  const html = '<h3>Pasos</h3><ol><li><p><strong>Corta</strong> <em>primero</em> <u>la cebolla</u></p></li></ol>';
  const externo = '<p style="color:red"><a href="mailto:ejemplo@example.com">Contacto</a><img alt="decoración" /></p>';
  expect(limpiarElaboracion(html + externo)).toBe(html + "<p><a>Contacto</a></p>");
  render(<EditorElaboracion valor={PREFIJO_ELABORACION + html + externo} alCambiar={vi.fn()} />);
  const campo = await screen.findByRole("textbox", { name: "Elaboración" });
  expect(campo.querySelector("h3")?.textContent).toBe("Pasos");
  expect(campo.querySelector("ol strong")?.textContent).toBe("Corta");
  expect(campo.querySelector("ol em")?.textContent).toBe("primero");
  expect(campo.querySelector("ol u")?.textContent).toBe("la cebolla");
  expect(campo.querySelector("img, [style]")).toBeNull();
});

// Comprueba que el formato llega a la API y se muestra al volver al detalle.
it("guarda y muestra la elaboración enriquecida de una receta", async () => {
  const { default: Recipes } = await import("./Recipes");
  const receta = { id: "receta-1", title: "Sopa", ingredients: null, image_url: null, foods: [], preparation: "Cocción" };
  const peticion = vi.fn(async (entrada: RequestInfo | URL, opciones?: RequestInit) => {
    const ruta = String(entrada);
    if (opciones?.method === "PATCH") return Response.json({ recipe: { ...receta, ...JSON.parse(String(opciones.body)) } });
    if (ruta.endsWith("/food-labels")) return Response.json({ labels: [] });
    if (ruta.endsWith("/shopping-section")) return Response.json({ present: false });
    return Response.json({ recipes: [receta] });
  });
  vi.stubGlobal("fetch", peticion);
  try {
    const usuario = userEvent.setup();
    render(<Recipes csrfToken="token" onSessionExpired={vi.fn()} />);
    await usuario.click(await screen.findByRole("button", { name: "Sopa" }));
    await usuario.click(screen.getAllByRole("button", { name: "Editar" })[0]);
    await usuario.selectOptions(await screen.findByRole("combobox", { name: "Estilo de párrafo" }), "3");
    await usuario.click(screen.getByRole("button", { name: "Guardar receta" }));
    expect(await screen.findByRole("heading", { name: "Cocción", level: 3 })).toBeTruthy();
    const guardado = peticion.mock.calls.find(([, opciones]) => opciones?.method === "PATCH")?.[1];
    expect(JSON.parse(String(guardado?.body)).preparation).toBe(PREFIJO_ELABORACION + "<h3>Cocción</h3>");
  } finally {
    vi.unstubAllGlobals();
  }
});

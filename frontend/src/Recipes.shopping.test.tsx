// @vitest-environment jsdom
// Comprueba la incorporación de recetas a la lista de la compra.
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import Recipes from "./Recipes";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

// Verifica que el icono del detalle devuelve al listado de recetas.
it("vuelve al listado desde el icono del detalle", async () => {
  vi.stubGlobal("fetch", vi.fn((entrada: RequestInfo | URL) => Promise.resolve(new Response(JSON.stringify(String(entrada).endsWith("/food-labels") ? { labels: [] } : { recipes: [{ id: "1", title: "Sopa", image_url: null, ingredients: null, preparation: null, foods: [] }] })))));
  const usuario = userEvent.setup();
  render(<Recipes csrfToken="token-csrf" onSessionExpired={vi.fn()} />);
  await usuario.click(await screen.findByRole("button", { name: "Sopa" }));
  const boton = screen.getByRole("button", { name: "Volver al listado" });
  expect(boton.querySelector("svg")).not.toBeNull();
  expect(boton.textContent).toBe("");
  expect(boton.closest("header")?.firstElementChild).toBe(screen.getByRole("heading", { name: "Sopa" }));
  await usuario.click(boton);
  expect(await screen.findByRole("button", { name: "Sopa" })).toBeTruthy();
});

// Comprueba que volver solo aparece cuando se proporciona un destino de origen.
it("muestra el icono de retorno antes de crear una receta", async () => {
  vi.stubGlobal("fetch", vi.fn((entrada: RequestInfo | URL) => Promise.resolve(new Response(JSON.stringify(String(entrada).endsWith("/food-labels") ? { labels: [] } : { recipes: [] })))));
  const volver = vi.fn();
  const usuario = userEvent.setup();
  render(<Recipes csrfToken="token-csrf" onSessionExpired={vi.fn()} onBack={volver} />);
  const boton = screen.getByRole("button", { name: "Volver" });
  expect(boton.nextElementSibling).toBe(screen.getByRole("button", { name: "Nueva receta" }));
  await usuario.click(boton);
  expect(volver).toHaveBeenCalledOnce();
});

// Comprueba que el icono accesible abre el formulario de creación.
it("abre una receta nueva mediante el icono", async () => {
  vi.stubGlobal("fetch", vi.fn((entrada: RequestInfo | URL) => Promise.resolve(new Response(JSON.stringify(String(entrada).endsWith("/food-labels") ? { labels: [] } : { recipes: [] })))));
  const usuario = userEvent.setup();
  render(<Recipes csrfToken="token-csrf" onSessionExpired={vi.fn()} />);
  const boton = screen.getByRole("button", { name: "Nueva receta" });
  expect(boton.querySelector("svg")).not.toBeNull();
  expect(boton.textContent).toBe("");
  await usuario.click(boton);
  expect(screen.getByRole("heading", { name: "Nueva receta" })).toBeTruthy();
});

it("añade la receta seleccionada a la lista de la compra", async () => {
  let terminar!: (respuesta: Response) => void;
  const peticion = vi.fn((entrada: RequestInfo | URL, _opciones?: RequestInit) => {
    const ruta = String(entrada);
    if (ruta.endsWith("/food-labels")) return Promise.resolve(new Response(JSON.stringify({ labels: [] })));
    if (ruta.endsWith("/recipes")) return Promise.resolve(new Response(JSON.stringify({ recipes: [
      { id: "receta-1", title: "Sopa", image_url: null, ingredients: "agua", preparation: null, foods: [] },
    ] })));
    if (ruta.endsWith("/recipes/receta-1/shopping-section") && (!_opciones?.method || _opciones.method === "GET")) return Promise.resolve(new Response(JSON.stringify({ present: false })));
    if (ruta.endsWith("/recipes/receta-1/shopping-section")) return new Promise<Response>((resolve) => { terminar = resolve; });
    return Promise.resolve(new Response("{}", { status: 404 }));
  });
  vi.stubGlobal("fetch", peticion);
  const usuario = userEvent.setup();
  render(<Recipes csrfToken="token-csrf" onSessionExpired={vi.fn()} />);
  await usuario.click(await screen.findByRole("button", { name: "Sopa" }));
  await waitFor(() => expect((screen.getAllByRole("button", { name: "Añadir a la lista de compra" })[0] as HTMLButtonElement).disabled).toBe(false));
  await usuario.click(screen.getAllByRole("button", { name: "Añadir a la lista de compra" })[0]);
  await waitFor(() => expect(peticion).toHaveBeenCalledWith(
    expect.stringMatching(/\/recipes\/receta-1\/shopping-section$/),
    expect.objectContaining({ method: "POST", headers: expect.any(Headers) }),
  ));
  const boton = screen.getAllByRole("button", { name: "Añadir a la lista de compra" })[0];
  expect((boton as HTMLButtonElement).disabled).toBe(true);
  terminar(new Response(JSON.stringify({ id: "seccion-1", name: "Sopa" }), { status: 201 }));
  expect((await screen.findByRole("status")).textContent).toContain("Receta añadida a la lista de compra.");
  const opciones = peticion.mock.calls.find(([ruta, opciones]) => String(ruta).endsWith("/shopping-section") && opciones?.method === "POST")?.[1] as RequestInit;
  expect((opciones.headers as Headers).get("X-CSRF-Token")).toBe("token-csrf");
});

---
name: testing-pragmatico
description: >-
  Use this when writing, reviewing, or pruning tests in any code project
  (especially with coding agents like Claude Code): decides what to test, what
  not to test, and how to set up a verification loop agents can't game.
---
# Testing pragmático

Basado en Anthropic (Claude Code best practices, Boris Cherny, equipo de Claude Code), Kent C. Dodds / Guillermo Rauch, Martin Fowler, DHH y Kent Beck.

**Principio:** el objetivo no es cobertura, es un loop de verificación que diga la verdad y que el agente no pueda engañar. "Write tests. Not too many. Mostly integration."

## 1. Antes de escribir un test, preguntá
- ¿Me ahorra tiempo de validación o protege algo que duele si se rompe? Si no, no lo escribas (Kent Beck).
- ¿Testea comportamiento observable (input → output, request → response, lo que ve el usuario) o detalle de implementación? Solo lo primero.
- ¿Seguiría pasando después de un refactor que no cambia el comportamiento? Si se rompería, está mal planteado.

## 2. Qué SÍ testear (prioridad)
1. **Typecheck + lint**: confianza barata, siempre en el loop.
2. **Integración en los bordes**: endpoints HTTP contra la app real (ej. Supertest) y una DB de test; no mockear todo el grafo de dependencias.
3. **Pocos E2E de flujos críticos** (4–5 pantallas o journeys que importan). Son los más difíciles de engañar.
4. **Unit tests solo para lógica no trivial**: cálculos, reglas de negocio, parsers, invariantes, auth, permisos, pagos.
5. **Regresión**: cada bug real que se arregla lleva un test que lo reproduce.

## 3. Qué NO testear (al pedo)
- Getters/setters, DTOs, constructores, wiring de framework, código generado.
- Tests que verifican "se llamó a este mock con estos args" en vez del resultado (verificá estado, no interacciones; Fowler).
- Mocks pesados de colaboradores internos. Mockeá solo bordes externos (APIs de terceros, mail, pagos).
- Snapshots gigantes que nadie revisa.
- Tests escritos para subir el % de coverage. No hay mandato de 100%.
- Duplicados: el mismo comportamiento ya cubierto por un test de integración.

## 4. Workflow con agentes de código
1. Dejá en `CLAUDE.md` / `AGENTS.md` los comandos exactos: correr un solo archivo de test, el suite, typecheck y lint.
2. Para features: el agente escribe tests de input/output, confirma que **fallan**, y se **commitean antes** de implementar.
3. Implementar **sin modificar esos tests**. Si un cambio puede editar el check que lo juzga, el check está roto.
4. Opcional: un segundo agente/revisor chequea que la implementación no esté overfitteada a los tests.
5. Si no hay test viable, dale otra forma de verificar: un comando, un script, o probar la UI en el browser.
6. No pedir "agregá tests" genérico: pedí qué comportamiento cubrir.

## 5. Tests flaky o lentos
- Un flaky se arregla o se borra. Nunca "retry until green": entrena al agente a reintentar en vez de arreglar.
- Si el suite es lento, el agente lo va a evitar: mantené rápido el loop de integración y separá los E2E.

## 6. Podar un suite existente
Para cada test, clasificalo:
- **Mantener**: comportamiento en bordes, lógica crítica, regresión real.
- **Reescribir**: valor real pero acoplado a implementación o lleno de mocks → pasarlo a integración/estado.
- **Borrar**: trivial, duplicado, flaky sin arreglo, o solo por coverage.
Entregá la lista con el motivo de cada uno antes de borrar nada.

## Fuentes
- https://www.anthropic.com/research/claude-code-best-practices
- https://x.com/bcherny/status/2007179861115511237
- https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/
- https://kentcdodds.com/blog/write-tests
- https://kentcdodds.com/blog/testing-implementation-details
- https://martinfowler.com/articles/mocksArentStubs.html
- https://dhh.dk/2014/tdd-is-dead-long-live-testing.html
- https://newsletter.kentbeck.com/p/to-test-or-not-to-test-thats-a-good

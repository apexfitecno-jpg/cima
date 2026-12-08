// CIMA · Recibe los avisos de Stripe y mantiene al día la tabla `suscripcion`.
//
// Secreto necesario (Supabase → Edge Functions → Secrets):
//   STRIPE_WEBHOOK_SECRET  secreto de firma del webhook (whsec_…)
// No necesita la clave secreta de Stripe: todos los datos vienen en los propios avisos.
// SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY los pone Supabase automáticamente.
//
// Eventos que hay que activar en Stripe:
//   checkout.session.completed, customer.subscription.updated, customer.subscription.deleted
//   (opcional: customer.subscription.created)
//
// Debe desplegarse SIN verificación JWT (Stripe no envía un token de Supabase); la seguridad
// la da la firma de Stripe, que se comprueba antes de hacer nada.

import Stripe from "npm:stripe@17";
import { createClient } from "npm:@supabase/supabase-js@2";

// La clave de API no se usa: solo se verifican firmas, que no llaman a Stripe.
const stripe = new Stripe("sk_sin_uso");
const cryptoProvider = Stripe.createSubtleCryptoProvider();
const db = createClient(
  Deno.env.get("SUPABASE_URL")!,
  Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!,
  { auth: { persistSession: false } },
);

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function estado(s: string): "activa" | "cancelada" | "caducada" {
  if (s === "active" || s === "trialing" || s === "past_due") return "activa"; // past_due: Stripe reintenta el cobro
  if (s === "canceled") return "cancelada";
  return "caducada"; // incomplete, incomplete_expired, unpaid, paused
}

const fecha = (segundos?: number | null) =>
  segundos ? new Date(segundos * 1000).toISOString().slice(0, 10) : null;

// deno-lint-ignore no-explicit-any
async function guardar(idUsuario: string, sub: any) {
  const item = sub.items?.data?.[0];
  // En versiones recientes de la API el fin de periodo está en el elemento de la suscripción
  const finPeriodo = sub.current_period_end ?? item?.current_period_end ?? null;
  const fila = {
    id_usuario: idUsuario,
    plan: "pro",
    fecha_inicio: fecha(sub.start_date) ?? new Date().toISOString().slice(0, 10),
    fecha_fin: fecha(sub.ended_at ?? finPeriodo),
    precio: item?.price?.unit_amount != null ? item.price.unit_amount / 100 : null,
    estado: estado(sub.status),
    stripe_customer_id: typeof sub.customer === "string" ? sub.customer : sub.customer?.id,
    stripe_subscription_id: sub.id,
  };
  const { error } = await db.from("suscripcion").upsert(fila, { onConflict: "stripe_subscription_id" });
  if (error) throw new Error(`No se pudo guardar la suscripción: ${error.message}`);
}

Deno.serve(async (req) => {
  if (req.method !== "POST") return new Response("Método no permitido", { status: 405 });

  const firma = req.headers.get("Stripe-Signature");
  const cuerpo = await req.text();
  // deno-lint-ignore no-explicit-any
  let evento: any;
  try {
    evento = await stripe.webhooks.constructEventAsync(
      cuerpo, firma ?? "", Deno.env.get("STRIPE_WEBHOOK_SECRET") ?? "", undefined, cryptoProvider);
  } catch {
    return new Response("Firma no válida", { status: 400 });
  }

  try {
    switch (evento.type) {
      case "checkout.session.completed": {
        const s = evento.data.object;
        if (s.mode !== "subscription" || !s.subscription || !UUID.test(s.client_reference_id ?? "")) break;
        // Alta: activa sin fecha de fin; la fija el siguiente aviso de la suscripción (renovación o cancelación).
        // Solo inserta: un aviso repetido nunca reactiva una suscripción ya cancelada.
        const { error } = await db.from("suscripcion").upsert({
          id_usuario: s.client_reference_id,
          plan: "pro",
          fecha_inicio: fecha(s.created),
          fecha_fin: null,
          precio: s.amount_total != null ? s.amount_total / 100 : null,
          estado: "activa",
          stripe_customer_id: typeof s.customer === "string" ? s.customer : s.customer?.id,
          stripe_subscription_id: String(s.subscription),
        }, { onConflict: "stripe_subscription_id", ignoreDuplicates: true });
        if (error) throw new Error(`No se pudo guardar la suscripción: ${error.message}`);
        break;
      }
      case "customer.subscription.created":
      case "customer.subscription.updated":
      case "customer.subscription.deleted": {
        const sub = evento.data.object;
        const { data, error } = await db.from("suscripcion").select("id_usuario")
          .eq("stripe_subscription_id", sub.id).maybeSingle();
        if (error) throw new Error(error.message);
        if (data) await guardar(data.id_usuario, sub); // si aún no existe, la crea checkout.session.completed
        break;
      }
    }
  } catch (e) {
    // Stripe reintentará el aviso más tarde; no se muestran datos del cliente en el registro
    console.error("stripe-webhook:", evento.type, evento.id, e instanceof Error ? e.message : "error");
    return new Response("Error interno", { status: 500 });
  }
  return new Response(JSON.stringify({ recibido: true }), { headers: { "Content-Type": "application/json" } });
});

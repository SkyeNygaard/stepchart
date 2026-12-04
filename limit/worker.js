// One more rating from this address now? 204 yes, 429 no (more than 10 in the last minute). The address comes from
// functions/rate.js as the header x-key; nothing is stored here.
export default {
  async fetch(request, env) {
    const { success } = await env.RATES.limit({ key: request.headers.get('x-key') || '' });
    return new Response(null, { status: success ? 204 : 429 });
  },
};

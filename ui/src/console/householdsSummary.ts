/**
 * "N of M homes … the other K kept full supply". M is the transformer's homes (dts.json), not the length of the
 * exported list: the list can hold only the homes the event touched.
 */
export function householdsSummary(affected: number, listed: number, dtHomes: number | undefined) {
  const total = Math.max(dtHomes ?? 0, listed, affected);
  if (affected === 0) return `No home on this transformer was banded, disconnected or tripped; all ${total} kept full supply.`;
  return `${affected} of ${total} homes on this transformer were banded, disconnected or tripped; the other ${total - affected} kept full supply.`;
}

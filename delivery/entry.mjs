import manifest from "./manifest.json";
import { delivery } from "./worker.mjs";

export default delivery(manifest);

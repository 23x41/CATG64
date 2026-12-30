globalThis.order = ["main"];
const { default: count, add } = await import("./count.mjs");
import data from "../data.json" with { type: "json" };
import { list } from "./lib/names.mjs";
add(1);
console.log("module says", count(), list, data.items.length, order.join());

/** Checks on data from the API. A reply that fails one is treated as no reply. */
import {hasId,object} from "./accounts.ts";

export type Guard<T>=(value:unknown)=>value is T;
export const text:Guard<string>=(value):value is string=>typeof value==="string";
export const flag:Guard<boolean>=(value):value is boolean=>typeof value==="boolean";
export const count:Guard<number>=(value):value is number=>Number.isSafeInteger(value) && Number(value)>=0;
export const real:Guard<number>=(value):value is number=>typeof value==="number" && Number.isFinite(value);
export const id:Guard<string>=hasId;
export const maybe=<T>(guard:Guard<T>):Guard<T|null>=>(value):value is T|null=>value===null || guard(value);
export const list=<T>(guard:Guard<T>):Guard<T[]>=>(value):value is T[]=>Array.isArray(value) && value.every(guard);
export const record=<T>(guard:Guard<T>):Guard<Record<string,T>>=>(value):value is Record<string,T>=>
  object(value) && Object.values(value).every(guard);
export const one=<T extends string>(...allowed:T[]):Guard<T>=>(value):value is T=>allowed.includes(value as T);
export const shape=<T>(fields:{[K in keyof T]-?:Guard<T[K]>}):Guard<T>=>(value):value is T=>
  object(value) && Object.entries<Guard<unknown>>(fields).every(([key,guard])=>guard(value[key]));
export const names=<T extends object>(labels:T)=>Object.keys(labels) as Extract<keyof T,string>[];

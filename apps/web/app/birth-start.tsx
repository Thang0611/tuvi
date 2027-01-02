"use client";

import {createContext,useContext} from "react";
import type {PalaceId} from "../lib/chart-map";

/** Parts under the form can name the palace somebody wants to read first. The form keeps it and the chart opens there. */
export const StartContext=createContext<((palace:PalaceId)=>void)|null>(null);
export const useStart=()=>useContext(StartContext);

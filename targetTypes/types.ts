/*
 * Copyright 2023 steadybit GmbH. All rights reserved.
 */

import { ExtensionId } from "../extensions/types";

export interface TargetTypeDescription {
  id: string;
  label: { one: string; other: string };
  /** The label without its category's name, for pages that already name it (an extension's page). */
  shortLabel?: { one: string; other: string };
  icon?: string;
  description?: string;
  extension: ExtensionId;
  releaseDate?: string;
  beta?: boolean;
  tags: string[];
}

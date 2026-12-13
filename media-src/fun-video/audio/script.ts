export type VoLine = {
  id: string;
  scene: string;
  text: string;
  startSec: number;
  speakingRate: number;
  sceneEndSec: number;
};

export const VOICE = "af_heart";
export const SPEED = 0.94;

export const MAIN_LINES: VoLine[] = [
  {id: "hook", scene: "hook", text: "Rune's the AI that sits next to Power BI Desktop and won't write without you.", startSec: 0.25, speakingRate: 0.94, sceneEndSec: 7.2},
  {id: "problem", scene: "problem", text: "Letting it touch a live report is the scary bit. One bad measure and the page looks cursed.", startSec: 7.45, speakingRate: 0.94, sceneEndSec: 14.7},
  {id: "solution", scene: "solution", text: "Rune shows the change, asks first, and you can undo.", startSec: 14.95, speakingRate: 0.94, sceneEndSec: 20.2},
  {id: "overview", scene: "overview", text: "It's a workbench, not a chat tab. Rune's on the left. Stages stay on the band.", startSec: 20.45, speakingRate: 0.94, sceneEndSec: 27.7},
  {id: "coreAsk1", scene: "coreAsk", text: "You ask for a rewrite. It drafts the formula and parks an approval card.", startSec: 27.95, speakingRate: 0.94, sceneEndSec: 38.7},
  {id: "coreAsk2", scene: "coreAsk", text: "Nothing hits the model until you click Approve.", startSec: 33.4, speakingRate: 0.94, sceneEndSec: 38.7},
  {id: "coreCode1", scene: "coreCode", text: "Code is a real formula box. Rune types. You keep the pen.", startSec: 38.95, speakingRate: 0.94, sceneEndSec: 49.7},
  {id: "coreCode2", scene: "coreCode", text: "The model map is Contoso tables, so you're not hunting.", startSec: 43.6, speakingRate: 0.94, sceneEndSec: 49.7},
  {id: "payoff1", scene: "payoff", text: "History's a change log you can actually read. Who did what.", startSec: 49.95, speakingRate: 0.94, sceneEndSec: 63.7},
  {id: "payoff2", scene: "payoff", text: "Undo's in the product. We demonstrated it on a throwaway model. That's all I'm claiming.", startSec: 54.6, speakingRate: 0.94, sceneEndSec: 63.7},
  {id: "diff", scene: "diff", text: "Working demo, built in the open. Contoso only. No fake awards.", startSec: 63.95, speakingRate: 0.94, sceneEndSec: 70.2},
  {id: "benefits", scene: "benefits", text: "You stay in charge. It asks first, shows the work, and you can walk it back.", startSec: 70.45, speakingRate: 0.94, sceneEndSec: 77.7},
  {id: "setup", scene: "setup", text: "Open the file in Desktop, pick it in the greeting, hit Launch.", startSec: 77.95, speakingRate: 0.94, sceneEndSec: 84.2},
  {id: "outro", scene: "outro", text: "The code lives on GitHub. Link's on the card.", startSec: 84.45, speakingRate: 0.94, sceneEndSec: 92.0},
];

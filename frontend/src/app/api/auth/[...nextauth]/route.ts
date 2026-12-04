import { authOptions } from "@/util/AuthOptions";
import NextAuth from "next-auth";

const handler = NextAuth(authOptions);

export { handler as GET, handler as POST };
// authOptions อยู่ที่ @/util/AuthOptions (route ของ Next export ได้แค่ GET/POST/... ไม่งั้น build type ไม่ผ่าน)
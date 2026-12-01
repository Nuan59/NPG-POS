export interface Gift {
  id: number;
  name: string;
  price: number;
  stock: number;
  wholesale_price?: number | string | null;
}

export interface OrderGift {
  id: number;
  name: string;
  item?: { name?: string } | null;
  amount: number;
  quantity: number;
}

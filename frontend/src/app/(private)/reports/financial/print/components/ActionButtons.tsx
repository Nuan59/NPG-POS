"use client";

import PdfLoading from "@/components/pdf/PdfLoading";
import FinancialReportPDF from "@/components/pdf/FinancialReportPDF";
import { Button } from "@/components/ui/button";
import { Printer } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import React from "react";

import { FinancialData, ModelData, OverviewData } from "../../../util/financialTypes";

interface ReportData {
  overview: OverviewData;
  monthlyData: FinancialData[];
  modelData: ModelData[];
  periodLabel: string;
}

interface ActionButtonsProps {
  data: ReportData;
}

const ActionButtons = ({ data }: ActionButtonsProps) => {
  const PDFDownloadLink = dynamic(
    () => import("@react-pdf/renderer").then((mod) => mod.PDFDownloadLink),
    {
      ssr: false,
      loading: () => <PdfLoading />,
    }
  );

  return (
    <div className="flex justify-between container mt-2">
      <Link href={`/reports`}>
        <Button variant={"outline"}>Return</Button>
      </Link>
      <PDFDownloadLink
        fileName={`รายงานการเงิน-${data.periodLabel.replace(/\s+/g, "-")}.pdf`}
        document={
          <FinancialReportPDF
            overview={data.overview}
            monthlyData={data.monthlyData}
            modelData={data.modelData}
            periodLabel={data.periodLabel}
          />
        }
      >
        <Button className="flex justify-between gap-2">
          <Printer size={"1.2rem"} opacity={"60%"} />
          Print
        </Button>
      </PDFDownloadLink>
    </div>
  );
};

export default ActionButtons;
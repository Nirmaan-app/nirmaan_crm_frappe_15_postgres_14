
export interface CRMTask{
	name: string
	creation: string
	modified: string
	owner: string
	modified_by: string
	docstatus: 0 | 1 | 2
	parent?: string
	parentfield?: string
	parenttype?: string
	idx?: number
	/**	Company : Link - Customers (CUST-####; the company merge)	*/
	company?: string
	/**	The company's shown name, when a task list loaded it with the task (`company.sales_reference_name`)	*/
	sales_reference_name?: string
	/**	Contact : Link - CRM Contacts	*/
	contact?: string
	/**	BOQ : Link - CRM BOQ	*/
	boq?: string
	/**	Task Profile : Data	*/
	task_profile?: string
	/**	Assigned Sales : Data	*/
	assigned_sales?: string
	/**	Title : Data	*/
	title?: string
	/**	Type : Data	*/
	type?: string
	/**	Date : Date	*/
	start_date?: string
	/**	Status : Data	*/
	status?: string
	/**	Reason : Data	*/
	reason?: string
	/**	Time : Time	*/
	time?: string
	/**	Remarks : Text	*/
	remarks?: string
}